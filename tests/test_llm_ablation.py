"""Frozen study tests. The HTTP transport is always mocked."""

import json
from functools import partial
from unittest.mock import patch

import httpx
import pytest

from tcg_intelligence.llm.ablation import Catalog, classify, observe, prepare, read, score, smoke
from tcg_intelligence.llm.analytics import Result, schemas
from tcg_intelligence.llm.simplified import V2, V3, normalize, snapshot
from tcg_intelligence.llm.supervised import Interface, Local, validate_answer

CASES = read("ablation_cases")["cases"]


@pytest.mark.parametrize("i", range(3))
def test_thinking_on_wire(i: int) -> None:
    model = Catalog.model_validate(read("models")).models[i]
    wire = []

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        assert ("think" in body) == (i == 1)
        if i == 1:
            assert body["think"] is False
        msg = {"role": "assistant", "content": ""}
        if body.get("tools"):
            msg["tool_calls"] = [
                {"function": {"name": "record_answer", "arguments": {"answer": 6}}}
            ]
        else:
            msg["content"] = '{"answer":6}'
        return httpx.Response(
            200,
            json={
                "model": model.tag,
                "done": True,
                "done_reason": "stop",
                "message": msg,
                "eval_count": 10,
                "prompt_eval_count": 100,
            },
        )

    opts = {
        **model.options(),
        "sync_client_kwargs": {
            "transport": httpx.MockTransport(handler),
            "event_hooks": {"response": [partial(observe, model, wire)]},
        },
    }
    provider = Interface("langchain", Local(model.tag), chain_options=opts)
    log = {"passes": []}
    with patch("tcg_intelligence.llm.ablation.ram", return_value=4096):
        smoke(provider, log)
    assert log["status"] == "compatible" and len(wire) == 2


def test_invalid_catalog() -> None:
    m = read("models")
    m["models"][1]["thinking"] = True
    with pytest.raises(ValueError):
        Catalog.model_validate(m)
    m = read("models")
    m["models"][0]["digest"] = "short"
    with pytest.raises(ValueError):
        Catalog.model_validate(m)


def test_snapshots() -> None:
    assert schemas() == read("analytics_schemas")
    assert snapshot() == read("v3_schemas")
    assert list(V2) == list(V3) and len(V2) == 5
    assert snapshot()["tools"][2:] == schemas()["tools"][2:]
    assert len(CASES) == 6


@pytest.mark.parametrize(
    ("i", "extra"),
    [
        (0, {"window": "2026-03-02"}),
        (1, {"window": "latest_week"}),
        (2, {"window": "2026-03-02", "collector_number": "007"}),
        (3, {"window": "latest_week", "top": 3}),
        (4, {"window": "2026-03-02/2026-04-06", "series": "week"}),
        (5, {"previous": "2026-03-02", "current": "2026-03-09"}),
    ],
)
def test_equivalence(i: int, extra: dict) -> None:
    c = CASES[i]
    tool = c["tool"]
    args = {"set_code": "F07", **extra}
    if i != 5:
        args["metric"] = c["expected"]["metric"]
    log = {"question": c["question"]}
    assert prepare("V3", tool, args, log) == prepare("V2", tool, c["expected"]["filters"], log)
    assert log["normalized"] == c["expected"]["filters"]
    assert Result.model_validate(c["expected"]).filters == log["normalized"]


@pytest.mark.parametrize(
    "bad",
    [
        {"window": "last month"},
        {"window": "2026-03-03"},
        {"set_code": None},
        {"collector_number": 7},
        {"collector_number": None},
        {"top": 3},
        {"top": 0},
        {"top": 21},
        {"top": 3, "series": "week", "collector_number": None},
        {"mode": "ranking"},
        {"period": "week"},
        {"window": "2026-03-09/2026-03-02"},
    ],
)
def test_rejections(bad: dict) -> None:
    args = {
        "set_code": "ÉON",
        "collector_number": "007",
        "metric": "total_copies",
        "window": "latest_week",
    }
    name = "query_card_adoption"
    assert normalize(name, V3[name](**args)).set_code == "ÉON"
    with pytest.raises(ValueError):
        prepare("V3", name, {**args, **bad}, {"question": "Card usage"})


def test_series_cannot_be_collapsed() -> None:
    with pytest.raises(ValueError, match="Weekly series"):
        prepare(
            "V3",
            CASES[4]["tool"],
            {"set_code": "F07", "metric": "penetration_rate", "window": "2026-03-02/2026-04-06"},
            {"question": CASES[4]["question"]},
        )


@pytest.mark.parametrize(
    ("raw", "kind"),
    [
        ({"message": {"content": ""}}, "empty"),
        ({"message": {"thinking": True}}, "thinking_only"),
        ({"done_reason": "length"}, "truncated"),
        ({"message": {"content": "hi"}}, "missing_call"),
        ({"message": {"content": "<tool_call>"}}, "malformed"),
        ({"message": {"tool_calls": [{}]}}, "conversion"),
        ({"error": "timeout"}, "runtime"),
    ],
)
def test_empty_diagnostics(raw: dict, kind: str) -> None:
    assert classify({"wire": [{"response": raw}], "status": "invalid_request"}) == kind


def test_wrong_population_or_reference_fails() -> None:
    c = CASES[3]
    r = Result.model_validate(c["expected"])
    answer = {
        "reference": r.execution_id[:10],
        "metric": r.metric,
        "unit": r.unit,
        "start": r.rows[0].start,
        "value": r.rows[0].value,
        "interpretation": "ranking",
    }
    log = {
        "status": "validated",
        "answer": json.dumps(answer),
        "normalized": r.filters,
        "result": r.model_dump(),
        "requests": [{"name": r.tool}],
        "final": validate_answer(r, json.dumps(answer)),
    }
    assert score(c, log)["success"]
    log["normalized"] = {**r.filters, "collector_number": "002"}
    assert not score(c, log)["numeric"] and not score(c, log)["population"]
    log["normalized"] = r.filters
    log["answer"] = json.dumps({**answer, "reference": "unknown"})
    assert not score(c, log)["success"]
