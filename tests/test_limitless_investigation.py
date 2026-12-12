"""Exercise the Phase 0.2.1 experiment without network access."""

import importlib.util
import json
from pathlib import Path

import httpx
import pytest

spec = importlib.util.spec_from_file_location(
    "limitless_experiment",
    Path(__file__).resolve().parents[1] / "scripts/investigate_limitless_api.py",
)
assert spec is not None and spec.loader is not None
investigation = importlib.util.module_from_spec(spec)
spec.loader.exec_module(investigation)


def test_discovery_filters_exact_game_id(tmp_path: Path) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/games"):
            return httpx.Response(200, json=[{"id": "PTCG", "name": "Pokémon TCG"}])
        assert dict(request.url.params) == {"game": "PTCG", "limit": "10"}
        return httpx.Response(
            200,
            json=[
                {"id": "pocket", "game": "POCKET"},
                {"id": "vgc", "game": "VGC"},
                {"id": "glc", "game": "PTCG", "format": "GLC"},
                {"id": "glc", "game": "PTCG"},
            ],
        )

    manifest = {"requests": []}
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        experiment = investigation.Experiment(client, tmp_path, manifest, interval=0)
        assert [row["id"] for row in investigation.discover(experiment, 10)] == ["glc"]
    assert manifest["duplicate_discovery_ids"] == ["glc"]


def test_unordered_top16_keeps_duplicates_and_excludes_invalid() -> None:
    rows = [{"placing": position} for position in (20, 16, 2, 1, 2.0, None, "3", True, 2.5)]
    result = investigation.top16(rows)
    assert [row["placing"] for row in result] == [1, 2, 2.0, 16]
    assert type(result[2]["placing"]) is float


def test_coverage_distinguishes_missing_from_null() -> None:
    result = investigation.coverage("card", [{"set": None}, {}, {"set": "X"}], "set")
    assert result[0]["missing_values"] == result[0]["explicit_null_values"] == 1
    assert result[0]["non_null_values"] == 1


@pytest.mark.parametrize("status", [401, 403, 429, 404, 302])
def test_http_errors_stop_and_capture_retry_after(tmp_path: Path, status: int) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(status, headers={"Retry-After": "30"})

    manifest = {"requests": []}
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        experiment = investigation.Experiment(client, tmp_path, manifest, interval=0)
        with pytest.raises(investigation.InvestigationError):
            experiment.get("/games", "games.json", list)
    assert len(manifest["requests"]) == 1
    assert manifest["requests"][0]["status"] == status
    assert manifest["requests"][0]["rate_limits"] == {"retry-after": "30"}
    assert not (tmp_path / "games.json").exists()


def test_retries_count_against_budget(tmp_path: Path) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(503)

    requests = [{} for _ in range(investigation.BUDGET - 1)]
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        experiment = investigation.Experiment(client, tmp_path, {"requests": requests}, interval=0)
        with pytest.raises(investigation.InvestigationError, match="budget"):
            experiment.get("/games", "games.json", list)
    assert len(requests) == investigation.BUDGET
    assert requests[-1]["status"] == 503


@pytest.mark.parametrize(
    "response",
    [
        httpx.Response(200, text="[]"),
        httpx.Response(200, json={"unexpected": True}),
        httpx.Response(200, content=b"[", headers={"Content-Type": "application/json"}),
    ],
)
def test_invalid_json_responses_are_not_saved(tmp_path: Path, response: httpx.Response) -> None:
    with httpx.Client(transport=httpx.MockTransport(lambda request: response)) as client:
        experiment = investigation.Experiment(client, tmp_path, {"requests": []}, interval=0)
        with pytest.raises(investigation.InvestigationError):
            experiment.get("/games", "games.json", list)
    assert not (tmp_path / "games.json").exists()


def test_inspection_writes_small_tournament_with_missing_decks(tmp_path: Path) -> None:
    for subdir in ("tournament_details", "standings"):
        (tmp_path / subdir).mkdir()
    investigation.write_json(
        tmp_path / "tournament_details/sample.json",
        {"id": "sample", "players": 3, "format": "STANDARD"},
    )
    investigation.write_json(
        tmp_path / "standings/sample.json",
        [
            {"placing": 2, "player": "private_fixture"},
            {"placing": 2, "decklist": None},
            {
                "placing": 1,
                "decklist": {
                    "pokemon": [{"count": 60, "name": "Synthetic card"}],
                    "trainer": [],
                    "energy": [],
                },
            },
        ],
    )
    manifest = {
        "selected_tournament_ids": ["sample"],
        "requests": [],
        "run_id": "test",
        "requested_tournaments": 1,
        "sample_label": "synthetic",
        "collection_timestamp_utc": None,
    }
    summary = investigation.inspect_run(tmp_path, tmp_path, manifest)
    assert summary["expected_top16"] == summary["top16_count"] == 3
    assert summary["missing_decklists"] == 2
    assert summary["complete_60_card_decklists"] == 1
    assert summary["tournaments"][0]["duplicate_placements"] == [2]
    assert summary["tournaments"][0]["missing_placements"] == [3]
    assert json.loads((tmp_path / "investigation_summary.json").read_bytes()) == summary
    standings = (tmp_path / "top16_standings.jsonl").read_text(encoding="utf-8")
    assert "private_fixture" not in standings
    assert len(standings.splitlines()) == 3
    assert (tmp_path / "tournaments_summary.csv").is_file()
    assert (tmp_path / "decklist_samples.jsonl").is_file()
    assert (tmp_path / "field_coverage.csv").is_file()
