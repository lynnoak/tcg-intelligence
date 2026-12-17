"""Frozen references and mock-only checks for supervised planning."""

from unittest.mock import Mock, patch

import pytest

from tcg_intelligence.llm.analytics import Result
from tcg_intelligence.llm.scope import constraints
from tcg_intelligence.llm.workflow import DEFAULT, ask, assess, configure, read

A = read("ablation_cases")["cases"]
B = read("reliability_cases")["cases"]
KEYS = {("F07", n) for n in ("002", "014", "005", "007", "雪")}


@pytest.fixture(autouse=True)
def memory(monkeypatch):
    monkeypatch.setattr("tcg_intelligence.llm.workflow.ram", lambda: 3000)


@pytest.mark.parametrize("case", A + B[:-1], ids=lambda c: c["id"])
def test_reference_scope(case):
    name, args = constraints(case["question"], KEYS, {})
    assert name == case["tool"]
    assert args == case.get("expected", case)["filters"]


def test_calendar():
    def dates(text):
        _, a = constraints("F07 penetration rate " + text, KEYS, {})
        return a["start"], a["end"]

    assert (
        dates("March 2026")
        == dates("latest available complete month")
        == ("2026-03-01", "2026-04-01")
    )
    assert dates("weekly March 2026") == ("2026-03-02", "2026-04-06")
    assert dates("2026-W10") == dates("2026-03-02 to 2026-03-09")
    assert dates("on 2026-03-03") == ("2026-03-03", "2026-03-04")


def test_exact_name_and_unicode():
    q = 'Total copies of "雪花" latest week'
    names = {"雪花": {("F07", "雪")}}
    assert constraints(q, KEYS, names)[1]["collector_number"] == "雪"
    assert (
        constraints("F07 printing 雪 total copies latest week", KEYS, {})[1]["collector_number"]
        == "雪"
    )
    names["雪花"].add(("F07", "007"))
    with pytest.raises(ValueError):
        constraints(q, KEYS, names)


@pytest.mark.parametrize(
    "q",
    [
        B[-1]["question"],
        "F07 printing 7 total copies latest week",
        "F07 penetration recently",
        "F07 sales latest week",
        "F07 or F08 usage share March 2026",
    ],
)
def test_no_guess(q):
    provider = Mock()
    session = Mock(printings=KEYS)
    log = ask(q, provider, session)
    assert log["calls"] == 0 and log["status"] == "clarify"
    assert not session.execute.called


def trial(i, requests, *, mutate=None, **options):
    case = A[i]
    r = Result(**case["expected"])
    if mutate:
        mutate(r)
    session = Mock(printings=KEYS)
    provider = Mock(wire=None)
    provider.start.side_effect = [([{"name": r.tool, "arguments": a}], "", []) for a in requests]
    provider.finish.side_effect = ValueError("Invalid interpretation")
    session.execute.return_value = r
    log = ask(case["question"], provider, session, **options)
    assert session.execute.call_count <= 1 and provider.start.call_count <= 2
    assert provider.finish.call_count == int(options.get("interpret", False))
    return log


def test_repair_series():
    raw = {"metric": "penetration_rate", "set_code": "F07", "window": "2026-03-02"}
    log = trial(4, [raw, dict(raw, window="2026-03-02/2026-04-06", series="week")])
    assert log["calls"] == 2 and log["repair"] == "succeeded"
    assert log["attempts"][0]["requests"][0]["arguments"] == raw
    assert assess(A[4], log)["success"]
    assert not assess(A[4], log)["initial"]


@pytest.mark.parametrize(
    "change",
    [
        {"set_code": None},
        {"top": 2},
        {"metric": "inclusion_rate"},
        {"collector_number": "007"},
        {"window": "2026-03-02"},
    ],
)
def test_failed_ranking(change):
    raw = {"metric": "total_copies", "set_code": "F07", "window": "latest_week", "top": 3}
    log = trial(3, [raw | change, {}])
    assert log["repair"] == "failed" and log["calls"] == 2
    assert log["outcome"]["execution"] == "not_run"
    assert trial(3, [raw | change], repair=False)["calls"] == 1


@pytest.mark.parametrize(
    "i,mutate",
    [
        (4, lambda r: r.rows.pop()),
        (3, lambda r: r.rows.reverse()),
        (0, lambda r: setattr(r.rows[0], "set_code", "F08")),
    ],
)
def test_incomplete(i, mutate):
    log = trial(i, [A[i]["expected"]["filters"]], schema="V2", mutate=mutate)
    assert (
        log["calls"] == 1 and "presentation" not in log and log["status"] == "incomplete_evidence"
    )


def test_v2_interpretation_failure():
    log = trial(0, [{}, A[0]["expected"]["filters"]], schema="V2", interpret=True)
    assert log["calls"] == 3 and "presentation" in log and "interpretation_error" in log


def test_config():
    with patch("tcg_intelligence.llm.workflow.Local") as local:
        local.return_value.client.list.return_value.models = [
            Mock(model=m["tag"], digest=m["digest"]) for m in read("models")["models"]
        ]
        for tag, v, key in [(DEFAULT, "V3", "window"), ("qwen2.5:7b", "V2", "start")]:
            p = configure(tag, v, "native")
            assert key in p.tools[0]["function"]["parameters"]["properties"]
            assert p.native.thinking is (False if tag == DEFAULT else None)
