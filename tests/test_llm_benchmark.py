import json
from pathlib import Path
from unittest.mock import Mock

import httpx
import pytest

from tcg_intelligence.llm.evaluation import scenario
from tcg_intelligence.llm.ollama_client import check
from tcg_intelligence.llm.registry import lookup

CASES = json.loads(
    (Path(__file__).parents[1] / "configs/llm/benchmark_cases.json").read_text(encoding="utf-8")
)["cases"]
CASE = CASES[0]
CALL = {"function": {"name": CASE["tool"], "arguments": CASE["args"]}}


def test_cases() -> None:
    assert len(CASES) == len({c["id"] for c in CASES}) == 12
    assert sum(c["language"] == "fr" for c in CASES) == 2
    for c in CASES:
        if c["tool"]:
            t = lookup(c["tool"])
            args = t.inputs.model_validate(c["args"])
            assert args.model_dump() == c["args"]
            assert isinstance(t.run(args), t.outputs)


def test_cycle() -> None:
    chat = Mock(side_effect=[{"tool_calls": [CALL]}, {"content": "50%"}])
    r = scenario(CASE, chat)
    assert all(r["score"].values())
    assert chat.call_args.args[1][-1]["role"] == "tool"
    assert "tools" not in chat.call_args.kwargs


@pytest.mark.parametrize(
    "calls",
    [
        [CALL, CALL],
        [{"function": {"name": "shell", "arguments": {}}}],
        [{"function": {"name": CASE["tool"], "arguments": {"top": 90}}}],
    ],
)
def test_rejection(calls: list) -> None:
    chat = Mock(return_value={"tool_calls": calls})
    r = scenario(CASE, chat)
    assert r["validation"] == "rejected" and "result" not in r and chat.call_count == 1


def test_incomplete() -> None:
    for chat in [Mock(side_effect=httpx.ReadTimeout("timeout")), Mock(return_value={})]:
        r = scenario(CASE, chat)
        assert r["runtime_error"] and not r["score"]["complete"]
    with pytest.raises(ValueError):
        check({"done": True, "done_reason": "length"})
    with pytest.raises(ValueError):
        check({"done": True, "done_reason": "stop", "prompt_eval_count": 4000, "eval_count": 100})


def test_followup_blocked() -> None:
    chat = Mock(side_effect=[{"tool_calls": [CALL]}, {"tool_calls": [CALL]}])
    r = scenario(CASE, chat)
    assert r["validation"] == "rejected follow-up"
    assert chat.call_count == 2 and "result" in r and not r["score"]["complete"]


def test_wrong_metric_valid_but_incorrect() -> None:
    call = {"function": {"name": CASE["tool"], "arguments": {**CASE["args"], "metric": "C2-001"}}}
    r = scenario(CASE, Mock(side_effect=[{"tool_calls": [call]}, {"content": "13%"}]))
    assert r["validation"] == "accepted" and r["score"]["selected"]
    assert not r["score"]["semantic"] and not r["score"]["facts_present"]


def test_malformed_tool() -> None:
    r = scenario(CASE, Mock(return_value={"tool_calls": [{}]}))
    assert r["validation"] == "rejected" and not r["score"]["selected"]
