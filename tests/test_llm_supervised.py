"""Check both local providers with in-memory Ollama responses."""

import json
from hashlib import sha256
from pathlib import Path
from unittest.mock import Mock, patch

import ollama
import pytest

from tcg_intelligence.llm import supervised as s
from tcg_intelligence.llm.analytics import Result, definitions
from tcg_intelligence.llm.evaluation import PROMPT

CONFIG = Path(__file__).parents[1] / "configs/llm"
EXPECTED = json.loads((CONFIG / "analytics_expected.json").read_text(encoding="utf-8"))
# The frozen scorer omits null fields from its comparison projection.
for key in ("I3", "P8"):
    EXPECTED[key]["forecast"]["reason"] = None
EXPECTED["P8"]["rows"][0]["value"] = None
RESULT = Result(execution_id="0123456789abcdef", **EXPECTED["I3"])
ANSWER = {
    "reference": "0123456789",
    "metric": "usage_share",
    "start": "2026-04-06",
    "value": 0.057692,
    "unit": "proportion",
    "interpretation": "forecast",
}
CALL = {"function": {"name": RESULT.tool, "arguments": RESULT.filters}}


def response(text: str, calls: list) -> ollama.ChatResponse:
    return ollama.ChatResponse(
        model=s.MODEL,
        done=True,
        done_reason="stop",
        prompt_eval_count=120,
        eval_count=50,
        message=ollama.Message(role="assistant", content=text, tool_calls=calls),
    )


@pytest.mark.parametrize("interface", ["native", "langchain"])
def test_lifecycle(interface: str) -> None:
    provider = s.Interface(interface, s.Local(s.MODEL))
    session = Mock()
    session.execute.return_value = RESULT
    with (
        patch(
            "ollama.Client.chat",
            side_effect=[response("", [CALL]), response(json.dumps(ANSWER), [])],
        ) as chat,
        patch.object(s, "ram", return_value=3000),
        patch("tcg_intelligence.llm.ollama_client.ram", return_value=3000),
    ):
        log = s.run("F07 usage share forecast for 2026-04-06", provider, definitions(session))
    assert log["status"] == "validated" and log["final"]["reference"] == RESULT.execution_id
    assert chat.call_count == 2 and session.execute.call_count == 1
    assert all(not c.kwargs["stream"] for c in chat.call_args_list)
    assert len(chat.call_args_list[0].kwargs["tools"]) == 5
    assert chat.call_args_list[1].kwargs["messages"][-1]["role"] == "tool"


@pytest.mark.parametrize(
    "bad",
    [
        {"reference": "unknown"},
        {"value": 0.5},
        {"unit": "percent"},
        {"metric": "penetration_rate"},
        {"start": "2026-03-30"},
        {"interpretation": "growth"},
    ],
)
def test_grounding(bad: dict) -> None:
    with pytest.raises(ValueError):
        s.validate_answer(RESULT, json.dumps({**ANSWER, **bad}))


@pytest.mark.parametrize("calls", [[{"name": "shell", "arguments": {}}], [CALL, CALL], []])
def test_no_execution(calls: list) -> None:
    mock = Mock()
    mock.start.return_value = calls, "", []
    session = Mock()
    log = s.run("test", mock, definitions(session))
    assert log["status"] == "invalid_request"
    session.execute.assert_not_called()
    mock.finish.assert_not_called()


def test_offline_unavailable_and_french() -> None:
    r = Result(execution_id=RESULT.execution_id, **EXPECTED["P8"])
    answer = {
        **ANSWER,
        "metric": "penetration_rate",
        "start": "2026-04-13",
        "value": None,
        "interpretation": "unavailable",
    }
    assert (
        s.validate_answer(r, json.dumps(answer), True)["interpretation"] == "Données indisponibles"
    )


@pytest.mark.parametrize(
    "question",
    ["F03 ranking", "top 2 printings for F07", "F07 sales", "F07 from 2026-03-01 to 2026-03-09"],
)
def test_scope(question: str) -> None:
    with pytest.raises(ValueError):
        s.guard(question, EXPECTED["P6"]["filters"])


def test_historical_reproduction() -> None:
    for name, digest in [
        ("tool_schemas", "1bad611ccf858fcc24772b81ea3cea273796d843d5c16d7483ea90d108e2d28f"),
        ("benchmark_cases", "393405d4f54183d44ea336fcb8a51e8822e774c45c518e018e55f077e1dc2cdc"),
    ]:
        assert sha256((CONFIG / f"{name}.json").read_text("utf8").encode()).hexdigest() == digest
    assert (
        sha256(PROMPT.encode()).hexdigest()
        == "1eab8a0ef10ef594c69e84a60814aba16b6deb8b6ea4707f40d6cc1424c59888"
    )
