from types import SimpleNamespace

import numpy as np
import pytest
from streamlit.testing.v1 import AppTest

from tcg_intelligence import knowledge as kb
from tcg_intelligence.knowledge_answer import Answer, respond


class Fake:
    tokenizer = SimpleNamespace(encode=lambda t, **kw: t.split())
    max_seq_length = 256

    def encode(self, texts, **kw):
        return np.eye(1, 384).repeat(len(texts), axis=0)


def test_selection():
    rows = kb.corpus()
    assert len(rows) == 16
    assert all(r["path"].startswith("docs/") and "catalog" not in r["path"] for r in rows)
    assert kb.digest(b"a") != kb.digest(b"b")
    assert rows == kb.corpus()
    assert len({r["id"] for r in rows}) == 16
    assert any("C1-001" in r["text"] and "C2-002" in r["text"] for r in rows)


def test_heading():
    (row,) = kb.chunks("a", "# Title\n## Section\n```\n# example\n```", {"Section": ("",)})
    assert row["section"] == "Title > Section" and row["end"] == 5


def test_index(tmp_path, monkeypatch):
    path = tmp_path / "test.npz"
    with pytest.raises(FileNotFoundError):
        kb.inspect(path)
    kb.build(Fake(), path=path)
    index = kb.inspect(path)
    assert kb.retrieve(index, Fake(), "q", 2)[0]["id"] == kb.corpus()[0]["id"]
    assert not kb.retrieve(index, Fake(), "q", budget=1)
    with pytest.raises(ValueError):
        kb.encode(Fake(), ["a b"], 1)
    monkeypatch.setattr(kb, "REV", "changed")
    with pytest.raises(ValueError):
        kb.inspect(path)


@pytest.mark.parametrize(
    "answer,ids", [("claim", ["wrong"]), ("$55", ["a"]), ("text", []), ("", [])]
)
def test_failure(answer, ids):
    hits = [{"id": "a"}]
    result = respond("q", hits, lambda *_: Answer(answer=answer, citations=ids))
    assert "answer" not in result and result["evidence"] == hits


def test_abstain():
    assert "seconds" not in respond("q", [])
    assert "seconds" not in respond("current price?", [{}])
    assert "failed" in respond("q", [{}], lambda *_: 1 / 0)["status"]


def render_test() -> None:
    from tcg_intelligence.knowledge_ui import render_knowledge

    render_knowledge("synthetic")


def test_session(monkeypatch, tmp_path):
    from tcg_intelligence import knowledge_ui as ui

    path = tmp_path / "test.npz"
    monkeypatch.setattr(ui, "inspect", lambda: kb.inspect(path))
    app = AppTest.from_function(render_test).run()
    assert app.warning
    kb.build(Fake(), path=path)
    calls = []
    monkeypatch.setattr(ui, "encoder", Fake)

    def mock(q, hits):
        calls.append(q)
        return respond(q, hits, lambda *_: Answer(answer="Verified", citations=[hits[0]["id"]]))

    monkeypatch.setattr(ui, "respond", mock)
    app.run()
    assert not calls
    app.button[0].click().run()
    app.button[0].click().run()
    assert len(calls) == 1 and app.text[0].value == "Verified"
    assert "Cited" in app.expander[0].label


def test_policy():
    app = AppTest.from_string(
        "from tcg_intelligence.knowledge_ui import render_knowledge\nrender_knowledge('real_local_research')"
    ).run()
    assert app.warning and not app.button


def test_share_denominator_error():
    claim = "Total copies grow faster than the number of distinct decks."
    result = respond("share", [{"id": "a"}], lambda *_: Answer(answer=claim, citations=["a"]))
    assert "answer" not in result
