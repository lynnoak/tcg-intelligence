"""Exercise the fourth workspace without an Ollama server or persistent data."""

from pathlib import Path
from unittest.mock import Mock, patch

import httpx
import pytest
from streamlit.testing.v1 import AppTest

from tcg_intelligence import analyst
from tcg_intelligence.config import Settings
from tcg_intelligence.llm.ablation import read
from tcg_intelligence.llm.analytics import Result
from tcg_intelligence.llm.presentation import render

APP = Path(__file__).parents[1] / "dashboard.py"


def _page() -> AppTest:
    with patch("tcg_intelligence.pipeline.dashboard_demo.evidence", side_effect=ValueError):
        app = AppTest.from_file(str(APP), default_timeout=20).run()
        return app.sidebar.radio[0].set_value("AI Analyst").run()


def _record(key: str) -> dict:
    item = (
        read("ablation_cases")["cases"][4]["expected"]
        if key == "series"
        else read("analytics_expected")[key]
    )
    if item.get("forecast"):
        item["forecast"].setdefault("reason", None)
        item["rows"][0].setdefault("value", None)
    r = Result(**item)
    return {
        "question": "Synthetic question",
        "outcome": {
            "scope": "verified_explicit_constraints",
            "evidence": "complete" if r.status != "unavailable" else "unavailable",
            "presentation": "rendered",
            "interpretation": "invalid",
        },
        "presentation": render(r),
        "status": "unsupported_answer",
        "repair": "not_needed",
        "seconds": 1.0,
        "calls": 2,
        "attempts": [],
    }


@pytest.mark.parametrize("key", ["I1", "I2", "P3", "P6", "series", "I3", "P5", "P8"])
def test_render_and_rerun(key):
    with (
        patch.object(analyst, "availability", return_value="Installed"),
        patch.object(analyst, "execute", return_value=_record(key)) as execute,
    ):
        app = _page()
        app.selectbox[0].select("Expansion adoption").run()
        assert app.text_area[0].value == analyst.EXAMPLES["Expansion adoption"]
        execute.assert_not_called()
        app.button[0].click().run()
        app.toggle[0].set_value(True).run()
        assert not app.exception and app.subheader
        assert any("interpretation" in i.value for i in app.info)
        assert bool(app.get("plotly_chart")) == (key in ("series", "P6", "P3"))
        app.button[1].click().run()
        assert not app.subheader and not app.text_area[0].value
        execute.assert_called_once()


def test_shared_workflow():
    provider = Mock(wire=None)
    provider.native.client.ps.return_value.models = []
    provider.start.return_value = (
        [
            {
                "name": "query_set_adoption",
                "arguments": {
                    "set_code": "F07",
                    "metric": "penetration_rate",
                    "window": "2026-03-02",
                },
            }
        ],
        "",
        [],
    )
    session = Mock(printings=set())
    session.execute.return_value = Result(**read("analytics_expected")["I1"])
    with (
        patch.object(analyst, "configure", return_value=provider),
        patch.object(analyst.demo, "evidence", return_value=(None, None)),
        patch.object(analyst, "open_business_database"),
        patch.object(analyst, "Analytics", return_value=session),
        patch.object(
            analyst, "resources", return_value={"ram_mib": 2048, "vram_mib": 5400, "loaded": []}
        ) as resources,
        patch("tcg_intelligence.llm.workflow.ram", return_value=2048),
    ):
        settings = Settings(data_use_policy="synthetic")
        result = analyst.execute(settings, analyst.EXAMPLES["Expansion adoption"], False)
        assert result["presentation"]["facts"][0]["numerator"] == 105
        assert "passes" not in result and "result" not in result
        resources.return_value["ram_mib"] = 2047
        assert "problem" in analyst.execute(settings, "question", False)
        session.execute.assert_called_once()
        provider.start.assert_called_once()
        provider.finish.assert_not_called()


@pytest.mark.parametrize("policy", ["real_local_research", "real_public", "real_commercial"])
def test_policy(policy):
    with patch.object(analyst, "configure") as setup:
        assert "problem" in analyst.execute(Settings(data_use_policy=policy), "ignored", False)
        setup.assert_not_called()


def test_offline():
    with patch.object(analyst.httpx, "get", side_effect=httpx.ConnectError("offline")):
        app = _page()
        assert not app.exception and app.button[0].disabled and app.warning
    assert analyst._value(None) == "Unavailable"
    assert analyst._value(0, "proportion") == "0.00%"


def test_missing_week_is_a_gap():
    import json

    log = _record("series")
    log["outcome"]["evidence"] = "partial"
    view = log["presentation"]
    view["status"] = "partial"
    view["facts"][1].update(value=None, status="undefined")
    view["facts"][2].update(value=0.0)
    with (
        patch.object(analyst, "availability", return_value="Installed"),
        patch.object(analyst, "execute", return_value=log),
    ):
        app = _page()
        app.text_area[0].set_value("Weekly series").run()
        app.button[0].click().run()
        assert not app.exception and app.warning
        trace = json.loads(app.get("plotly_chart")[0].proto.spec)["data"][0]
        assert trace["connectgaps"] is False
        assert app.dataframe[0].value["value"].isna().tolist() == [False, True, False, False, False]
        assert app.dataframe[0].value["value"].iloc[2] == 0


@pytest.mark.parametrize("clarify", [True, False])
def test_no_unverified_results(clarify):
    log = _record("I1")
    log["outcome"]["scope"] = "mismatch"
    if clarify:
        log.update(status="clarify", repair="failed", final="Please clarify.")
    with (
        patch.object(analyst, "availability", return_value="Installed"),
        patch.object(analyst, "execute", return_value=log),
    ):
        app = _page()
        app.text_area[0].set_value("Incomplete").run()
        app.button[0].click().run()
        assert not app.exception and not app.metric and not app.subheader
        assert app.warning if clarify else app.error
