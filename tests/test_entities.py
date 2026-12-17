"""Offline V4 scope, synthetic fixtures and bounded execution."""

import json
from datetime import date
from pathlib import Path
from unittest.mock import Mock, patch

import pytest
from streamlit.testing.v1 import AppTest

from tcg_intelligence import analyst
from tcg_intelligence.entities import Catalog, detect, normalized
from tcg_intelligence.llm.analytics import Result
from tcg_intelligence.llm.entity_requests import CARD, plan, schema, scope
from tcg_intelligence.llm.workflow import ask, read

CASES = json.loads(Path("configs/llm/entity_cases.json").read_text(encoding="utf-8-sig"))
KEYS = {("F07", "007"), ("F08", "002")}
LABEL = "Bright Star ex"


@pytest.fixture
def catalog():
    return Catalog(
        {("PTCG", s, n): LABEL for s, n in KEYS},
        {"F07": "Silver Garden"},
        {"F07": date(2026, 1, 1), "F08": date(2026, 2, 1)},
        "synthetic fixture",
    )


def test_detection(catalog):
    assert detect("total bright star ex", {"Bright Star", LABEL})[0] == "bright star ex"
    assert detect("total bright star exx", {LABEL})[0] is None
    assert detect("energy", {"Energy"})[0] is None
    assert normalized("  E\u0301cho  EX ") == "\u00e9cho ex"
    assert normalized("Echo ex") != normalized("Echo")
    assert catalog.resolve("Bright Star").status == "unknown"
    assert catalog.resolve(LABEL, number="7").status == "conflict"
    assert catalog.resolve("bright  STAR ex", number="007").identities == (("PTCG", "F07", "007"),)
    assert catalog.resolve(code="F07", number="007").status == "resolved"
    assert catalog.resolve(LABEL, code="F08", expansion="Silver Garden").status == "conflict"
    assert catalog.resolve(LABEL, expansion="silver garden").status == "resolved"
    assert catalog.resolve(LABEL, policy="clarify").status == "clarify"
    assert catalog.resolve(LABEL, policy="latest").basis.endswith("2026-02-01")
    catalog.dates["F07"] = catalog.dates["F08"]
    assert catalog.resolve(LABEL, policy="latest").status == "clarify"
    catalog.dates.clear()
    assert catalog.resolve(LABEL, policy="latest").status == "clarify"


def test_limit(catalog):
    for i in range(4):
        catalog.cards["PTCG", "F07", str(i)] = LABEL
    assert catalog.resolve(LABEL, "F07").status == "clarify"
    assert catalog.resolve(LABEL, "F07", policy="all").status == "resolved"
    r = catalog.resolve(LABEL, policy="all")
    assert len(r.identities) == 6 and r.status == "limit"
    with pytest.raises(ValueError):
        plan(
            CARD,
            {
                "window": "latest_week",
                "metric": "total_copies",
                "card_name": LABEL,
                "selection": "all",
            },
            catalog,
            "all",
        )


@pytest.mark.parametrize("source,q,expected", CASES)
def test_frozen(catalog, source, q, expected):
    if source == "fiction-2":
        catalog = Catalog.fiction(KEYS)
    log = {}
    if expected == "clarify":
        with pytest.raises(ValueError):
            scope(q, catalog, KEYS, log)
        assert len(log["choices"]) == 3
        for candidate in log["choices"].values():
            scope(candidate, catalog, KEYS, {})
        return
    tool, requests = scope(q, catalog, KEYS, log)
    assert [
        r["set_code"] + ("/" + r["collector_number"] if tool == CARD else "") for r in requests
    ] == expected
    if tool != CARD:
        assert (
            plan(
                tool,
                {
                    "expansion_name": "Silver Garden",
                    "metric": "penetration_rate",
                    "window": "2026-03-01/2026-04-01",
                },
                catalog,
                "exact",
            )
            == requests
        )
    elif source == "fiction-2":
        assert requests == [read("ablation_cases")["cases"][2]["expected"]["filters"]]
    else:
        assert (
            plan(
                tool,
                {
                    "card_name": LABEL,
                    "selection": log["selection"],
                    "metric": "total_copies",
                    "window": requests[0]["start"] + "/" + requests[0]["end"],
                },
                catalog,
                log["selection"],
            )
            == requests
        )


def test_policy(catalog):
    with pytest.raises(ValueError):
        Catalog.portfolio("synthetic", Path("catalog-v2"))
    catalog.provenance = "private portfolio-v1"
    with pytest.raises(ValueError):
        scope(CASES[0][1], catalog, KEYS, {})
    assert schema()["version"] == "4.0"


@pytest.mark.parametrize("fail", [False, True])
def test_comparison(catalog, monkeypatch, fail):
    monkeypatch.setattr("tcg_intelligence.llm.workflow.ram", lambda: 3000)
    provider = Mock(wire=None)
    raw = {"card_name": LABEL, "selection": "all", "metric": "total_copies", "window": "2026-03-02"}
    provider.start.return_value = ([{"name": CARD, "arguments": raw}], "", [])
    session = Mock(printings=KEYS)

    def fixture_result(name, request):
        if fail and request.set_code == "F08":
            raise ValueError("fixture failure")
        data = read("ablation_cases")["cases"][2]["expected"]
        data["filters"] = request.model_dump()
        data["rows"][0].update(set_code=request.set_code, collector_number=request.collector_number)
        return Result(**data)

    session.execute.side_effect = fixture_result
    log = ask(CASES[3][1], provider, session, schema="V4", catalog=catalog)
    assert log["calls"] == provider.start.call_count == 1
    app = AppTest.from_string(
        "import streamlit as st\nfrom tcg_intelligence.analyst import show\nshow(st.session_state.record, None, '#336699')",
        default_timeout=15,
    )
    app.session_state.record = log
    app.run()
    assert not app.exception and app.dataframe and app.get("plotly_chart")
    assert len(app.expander) == (2 if fail else 3)
    assert session.execute.call_count == log["executions"] == 2
    assert [r["normalized"]["set_code"] for r in log["comparison"]] == ["F07", "F08"]
    assert ("error" in log["comparison"][1]) == fail
    for row in log["comparison"][: 1 if fail else 2]:
        assert row["presentation"]["coverage"] and row["presentation"]["provenance"]
        assert row["normalized"]["end"] == "2026-03-09"
        assert row["normalized"]["metric"] == "total_copies"


def test_rejection(catalog, monkeypatch):
    monkeypatch.setattr("tcg_intelligence.llm.workflow.ram", lambda: 3000)
    provider = Mock(wire=None)
    session = Mock(printings=KEYS)
    provider.start.return_value = (
        [
            {
                "name": CARD,
                "arguments": {
                    "set_code": "F08",
                    "collector_number": "002",
                    "metric": "total_copies",
                    "window": "2026-03-02",
                },
            }
        ],
        "",
        [],
    )
    log = ask(
        'Total copies of "BRIGHT   Star ex" F07 during the week of March 2, 2026',
        provider,
        session,
        schema="V4",
        catalog=catalog,
    )
    assert log["calls"] == 2 and not session.execute.called
    assert ask(CASES[5][1], provider, session, schema="V4", catalog=catalog)["calls"] == 0


def test_confirm_selection(catalog):
    q = CASES[-1][1]
    record = ask(q, Mock(), Mock(printings=KEYS), schema="V4", catalog=catalog)
    with (
        patch.object(analyst, "availability", return_value="Installed"),
        patch.object(analyst, "execute", return_value=record) as execute,
    ):
        app = AppTest.from_string(
            "from tcg_intelligence.analyst import render_analyst\nrender_analyst(None,None,'#336699')",
            default_timeout=15,
        ).run()
        app.text_area[0].set_value(q).run()
        app.button[0].click().run()
        app.button[0].click().run()
        app.selectbox[1].select("All observed printings").run()
        app.button[2].click().run()
        assert not app.exception and "all printings" in app.text_area[0].value
        execute.assert_called_once()
        app.button[0].click().run()
        assert execute.call_count == 2
