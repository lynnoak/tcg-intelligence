import json
from pathlib import Path

import pytest
from ollama import Tool

from tcg_intelligence.llm.registry import REGISTRY, lookup, schemas


def test_snapshot() -> None:
    snapshot = Path(__file__).parents[1] / "configs/llm/tool_schemas.json"
    assert json.loads(snapshot.read_text(encoding="utf-8")) == schemas()
    assert len(REGISTRY) == 3
    for name, item in schemas().items():
        tool = lookup(name)
        assert tool.name == name
        assert item["input"] == tool.inputs.model_json_schema()
        assert item["output"] == tool.outputs.model_json_schema()
        wire = Tool.model_validate(item["tool"]).model_dump(exclude_none=True)
        assert wire["function"]["name"] == name
        for key, prop in wire["function"]["parameters"]["properties"].items():
            assert prop["type"] == item["tool"]["function"]["parameters"]["properties"][key]["type"]
        if "metric" in item["input"]["properties"]:
            assert list(tool.metrics) == item["input"]["properties"]["metric"]["enum"]


def test_unknown() -> None:
    with pytest.raises(ValueError, match="Unknown tool"):
        lookup("delete")
