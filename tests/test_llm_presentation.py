"""Exercise deterministic presentation with checked-in synthetic references only."""

import json
from unittest.mock import Mock, patch

import httpx
import pytest

from tcg_intelligence.llm.ablation import read, score
from tcg_intelligence.llm.analytics import (
    AnomalyRequest,
    MonitorResult,
    Result,
    definitions,
    model_view,
)
from tcg_intelligence.llm.presentation import render
from tcg_intelligence.llm.supervised import run

CASES = read("ablation_cases")["cases"]


def evidence(i: int) -> Result:
    return Result(execution_id="1234567890abcdef", **CASES[i - 1]["expected"])


def scenario(
    r: Result, question: str, reply: str | Exception | None, *, interpret: bool = True
) -> dict:
    provider = Mock()
    session = Mock()
    session.execute.return_value = r
    provider.start.return_value = ([{"name": r.tool, "arguments": r.filters}], "", [])
    if isinstance(reply, Exception):
        provider.finish.side_effect = reply
    else:
        provider.finish.return_value = reply
    with patch("tcg_intelligence.llm.supervised.ram", return_value=3000):
        record = run(question, provider, definitions(session), interpret=interpret)
    assert provider.finish.call_count == int(interpret)
    session.execute.assert_called_once()
    return record


def answer(r: Result, kind: str) -> str:
    return json.dumps(
        {
            "reference": r.execution_id[:10],
            "metric": r.metric,
            "unit": r.unit,
            "start": r.rows[0].start,
            "value": round(r.rows[0].value, 6),
            "interpretation": kind,
        }
    )


def test_series_and_provenance() -> None:
    r = evidence(5)
    v = render(r)
    assert render(r) == v
    assert len(v["facts"]) == len(v["coverage"]) == 5
    assert v["facts"] == CASES[4]["expected"]["rows"]
    assert v["coverage"] == CASES[4]["expected"]["coverage"]
    assert v["provenance"]["batch_id"] == r.batch_id
    assert v["source_limitations"] == r.limitations and v["unit"] == "proportion"


def test_ranking_without_interpretation() -> None:
    r = evidence(4)
    record = scenario(r, CASES[3]["question"], None, interpret=False)
    assert record["status"] == "evidence_only"
    assert record["outcome"] == {
        "request": "validated",
        "execution": "succeeded",
        "availability": "available",
        "presentation": "rendered",
        "scope": None,
        "interpretation": "not_requested",
        "success": None,
    }
    assert "final" not in record and "answer" not in record
    assert [
        (x["rank"], x["collector_number"], x["value"]) for x in record["presentation"]["facts"]
    ] == [(1, "002", 52), (2, "014", 44), (3, "005", 40)]
    assert r.filters["collector_number"] is None


@pytest.mark.parametrize(
    ("reply", "state"),
    [
        ("", "missing"),
        (None, "missing"),
        ("unsupported claim", "invalid"),
        (httpx.ReadTimeout("timeout"), "unavailable"),
    ],
)
def test_failure_preserves_evidence(reply: str | Exception | None, state: str) -> None:
    r = evidence(1)
    log = scenario(r, CASES[0]["question"], reply)
    assert log["presentation"] == render(r)
    assert log["outcome"]["interpretation"] == state and log["interpretation_error"]
    assert "final" not in log and "interpretation" not in log


@pytest.mark.parametrize(("i", "category"), [(4, "ranking"), (6, "growth")])
def test_null_rejection_still_scores_as_failure(i: int, category: str) -> None:
    r = evidence(i)
    payload = json.loads(answer(r, category))
    payload["value"] = None
    record = scenario(r, CASES[i - 1]["question"], json.dumps(payload))
    assert record["outcome"]["interpretation"] == "invalid"
    assert "final" not in record and record["presentation"] == render(r)
    assert not score(CASES[i - 1], record)["success"]


def test_growth_signed_and_exact() -> None:
    r = evidence(6)
    v = render(r)
    assert v["details"]["growth"] == r.growth.model_dump()
    text = " ".join(v["lines"])
    assert (
        "+0.512821 pp" in text and "-0.341880 pp" in text and "Other Cards · +0.042735 pp" in text
    )


def test_correct_interpretation_wrong_scope() -> None:
    r = evidence(5)
    r.rows = r.rows[-1:]
    r.coverage = r.coverage[-1:]
    r.filters["start"] = r.rows[0].start
    log = scenario(r, CASES[4]["question"], answer(r, "observation"))
    assert log["outcome"]["interpretation"] == "validated" and log["outcome"]["success"] is None
    assert len(log["presentation"]["facts"]) == 1
    assert not score(CASES[4], log)["success"]


def test_french_success() -> None:
    r = evidence(2)
    log = scenario(r, CASES[1]["question"], answer(r, "observation"))
    assert log["presentation"]["language"] == "fr"
    assert "compétition" in log["interpretation"]["label"]
    assert "ventes" in log["presentation"]["limitations"]
    assert log["interpretation"]["reference"] == r.execution_id
    assert score(CASES[1], log)["success"]


def test_unicode_and_zero() -> None:
    r = evidence(3)
    r.rows[0].set_code = "ÉON"
    r.filters["set_code"] = "ÉON"
    r.rows[0].value = 0.0
    r.rows[0].numerator = 0
    text = " ".join(render(r, True)["lines"])
    assert "ÉON 007" in text and "0.0 exemplaires" in text


def test_absent_forecast() -> None:
    data = read("analytics_expected")["P8"]
    data["forecast"]["reason"] = None
    data["rows"][0]["value"] = None
    r = Result(**data)
    v = render(r, True)
    assert v["facts"][0]["value"] is None and v["status"] == "unavailable"
    assert v["details"]["forecast"]["target_week"] == "2026-04-06"
    assert "indisponible" in " ".join(v["lines"])
    assert v["provenance"]["evaluation_sha256"] == r.evaluation_sha256


def test_threshold_only_when_supplied() -> None:
    data = read("analytics_expected")["P5"]
    original = Result(**data)
    assert render(original)["details"]["anomaly"]["threshold"] is None
    x = data["anomaly"]
    raw = {
        **data,
        "coverage": data["coverage"][0],
        "score": x["score"],
        "threshold": 0.0,
        "metrics": {
            "C2-002": {
                "current": data["rows"][0]["value"],
                "median": x["median"],
                "status": x["metric_status"],
                "reference_weeks": x["reference_weeks"],
            }
        },
    }
    with patch("tcg_intelligence.llm.analytics.detect_set_anomalies", return_value=[raw]):
        data.update(model_view(AnomalyRequest(**data["filters"]), include_threshold=True))
    v = render(MonitorResult(**data))
    assert v["details"]["anomaly"]["assessment"] == "flagged"
    assert v["details"]["anomaly"]["threshold"] == 0.0
    assert "threshold 0.0" in " ".join(v["lines"])
