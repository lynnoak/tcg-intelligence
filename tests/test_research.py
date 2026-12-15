"""Private Portfolio policy and artifact regression checks without API access."""

from argparse import Namespace
from pathlib import Path
from unittest.mock import patch

import httpx
import pytest

from tcg_intelligence.adapters.card_clients import RequestBudget, RequestBudgetError
from tcg_intelligence.config import Settings
from tcg_intelligence.ml.artifacts import digest, write
from tcg_intelligence.pipeline import private_analytics as analytics
from tcg_intelligence.pipeline import research
from tcg_intelligence.pipeline.private_models import experiment
from tcg_intelligence.storage.retention import RESEARCH, limitless_retention_block


@pytest.mark.parametrize("policy", ["synthetic", "real_public", "real_commercial", RESEARCH])
def test_private_scope(policy: str) -> None:
    assert limitless_retention_block(policy)
    assert (limitless_retention_block(policy, portfolio=True) is None) == (policy == RESEARCH)


@pytest.mark.parametrize(
    "change",
    [
        {},
        {"max_pages": 46},
        {"request_budget": 201},
        {"replay": True},
        {"target": "fiction"},
        {"end": research.START},
    ],
)
def test_frozen_plan(tmp_path: Path, change: dict) -> None:
    settings = Settings(project_root=tmp_path, data_use_policy=RESEARCH)
    args = Namespace(
        **(
            {
                "max_pages": 45,
                "request_budget": 200,
                "end": research.END,
                "replay": False,
                "dry_run": True,
                "target": "tcg_intelligence",
            }
            | change
        )
    )
    directory = research.paths(settings)[0]
    with patch.object(research, "acquire") as live:
        if change:
            with pytest.raises(ValueError):
                research.execute(settings, args, directory)
        else:
            assert research.execute(settings, args, directory) == 0
        live.assert_not_called()
        assert not directory.exists()


def test_catalog_shares_core_retry_budget() -> None:
    replies = iter([503, 200])
    with httpx.Client(
        transport=httpx.MockTransport(lambda req: httpx.Response(next(replies), json={}))
    ) as client:
        budget = RequestBudget(client, maximum=2, timeout=10, sleep=lambda _: None)
        budget.get("core", "detail", "https://example.invalid")
        with pytest.raises(RequestBudgetError):
            budget.get("catalog", "set", "https://example.invalid")
        assert [x.status for x in budget.attempts] == [503, 200]


def test_real_artifact_selection(tmp_path: Path) -> None:
    settings = Settings(project_root=tmp_path, data_use_policy=RESEARCH)
    base = research.paths(settings)[1]
    base.mkdir(parents=True)
    identity = {"origin": "real", "batch_id": "local"}
    for n in analytics.OUTPUTS:
        write(base / n, identity)
    for dataset in ("portfolio-v1", "fiction-2"):
        write(base / "forecasts.json", [dict(identity, dataset=dataset)])
        write(
            base / "analysis_manifest.json",
            {"identity": identity, "hashes": {n: digest(base / n) for n in analytics.OUTPUTS}},
        )
        if dataset == "portfolio-v1":
            assert analytics.verify_outputs(settings, identity) == base
        else:
            with pytest.raises(ValueError, match="Mixed"):
                analytics.verify_outputs(settings, identity)
    (base / "forecasts.json").unlink()
    with pytest.raises(OSError):
        analytics.verify_outputs(settings, identity)


def test_refuse_synthetic_or_missing_history(tmp_path: Path) -> None:
    for origin in ("synthetic", "real"):
        with pytest.raises(ValueError):
            experiment(tmp_path, {"origin": origin}, [], [])
    assert not list(tmp_path.iterdir())


def test_private_minimization() -> None:
    from tcg_intelligence.adapters.card_sampling import _listing
    from tcg_intelligence.adapters.portfolio_acquisition import minimize_event

    detail = {
        "id": "a" * 24,
        "game": "PTCG",
        "format": "STANDARD",
        "date": "2026-09-10T00:00:00Z",
        "isOnline": True,
    }
    rows = [
        {
            "placing": i,
            "name": "discard",
            "player": "discard",
            "country": "discard",
            "decklist": {"invalid": "discard"},
        }
        for i in [1, 64, 65]
    ]
    h = "a" * 64
    result = minimize_event(
        _listing(detail),
        detail,
        rows,
        listing_page=1,
        listing_sha256=h,
        detail_sha256=h,
        standings_sha256=h,
    )
    assert len(result.standings) == 2
    assert all(not r.cards and r.deck_state == "invalid" for r in result.standings)
    assert "discard" not in result.model_dump_json()


def test_references_without_selection() -> None:
    from tcg_intelligence.ml.features import PEN
    from tcg_intelligence.ml.forecasting import LAST, MEAN, RIDGE, fold

    data = [
        {
            "week": "2026-12-07",
            "origin": "2026-11-30",
            "set_code": "A",
            "reason": "incomplete history",
            "coverage": {"status": "sufficient"},
            "labels": {PEN: None},
            "x": [0.25, None, None, None, None, None],
        }
    ]
    refs = fold(data, "2026-12-07", PEN, references=True)[0]["predictions"]
    assert refs == {LAST: 0.25, MEAN: None, RIDGE: None}
    data[0]["x"][2] = 0.2
    assert fold(data, "2026-12-07", PEN, references=True)[0]["predictions"][MEAN] == 0.2
    assert fold(data, "2026-12-07", PEN)[0]["predictions"][LAST] is None


def test_reviewed_inventory_anchor_and_collision() -> None:
    from tcg_intelligence.adapters.card_matching import Printing, SetMapping, match_printings
    from tcg_intelligence.pipeline.catalog_refresh import REVIEWED

    assert len(REVIEWED) == 17 and REVIEWED["30C"] == ("30th", "1")
    assert REVIEWED["WHT"][0] != REVIEWED["BLK"][0]
    m = SetMapping("ASC", "me02.5", "Example", "1")
    inv = {
        "id": m.catalog_id,
        "name": m.name,
        "cards": [{"id": "me02.5-001", "localId": "001", "name": "Example"}],
    }
    assert match_printings([Printing("1")], m, inv)[0].status == "unmatched"
    assert (
        match_printings([Printing("1")], m, inv, reviewed_inventory=True)[0].status
        == "numeric-padding"
    )
    assert (
        match_printings([Printing("1"), Printing("001")], m, inv, reviewed_inventory=True)[0].status
        == "ambiguous"
    )
    assert (
        match_printings([Printing("1", ("Other",))], m, inv, reviewed_inventory=True)[0].status
        == "conflicting"
    )


def test_versioned_metadata(tmp_path: Path) -> None:
    root = tmp_path / "catalog-v2"
    root.mkdir()
    write(root / "catalog.json", {"matches": []})
    write(root / "requests.json", [])
    write(
        root / "analysis_manifest.json",
        {
            "identity": {
                "enrichment": digest(root / "catalog.json"),
                "ledger": digest(root / "requests.json"),
            }
        },
    )
    assert analytics.metadata(root) == ({}, {}, {})
    write(root / "catalog.json", {"matches": [{}]})
    with pytest.raises(ValueError, match="Stale"):
        analytics.metadata(root)


def test_watchlist_formatting(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.syspath_prepend(str(Path(__file__).parents[1]))
    from dashboard import forecast_text

    assert forecast_text(0.1, 0.12) == "10.00% (-2.00 pp)"
    assert forecast_text(0, 0) == "0.00% (+0.00 pp)"
    assert forecast_text(None, None) == "Insufficient history"
