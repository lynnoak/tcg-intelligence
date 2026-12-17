import pytest
from pydantic import ValidationError

from tcg_intelligence.llm.benchmark_tools import adoption, growth
from tcg_intelligence.llm.contracts import CardQuery, Growth, SetQuery


@pytest.mark.parametrize(
    "bad",
    [
        {"collector_number": 7},
        {"collector_number": "7"},
        {"collector_number": "001"},
        {"metric": "C2-001"},
        {"set_code": "unknown"},
        {"top": "1"},
        {"top": True},
        {"top": 6},
        {"top": 0},
        {"period": "year"},
        {"start": "2026-01-13"},
        {"start": "2026-01-19"},
        {"end": "2026-01-12"},
        {"query": "SELECT"},
        {"start": "2026-01-05", "end": "2026-01-26", "period": "total"},
    ],
)
def test_reject_invalid(bad: dict) -> None:
    with pytest.raises(ValidationError):
        CardQuery.model_validate({"set_code": "NOVA", "metric": "C1-001", **bad})


def test_exact_printing() -> None:
    q = CardQuery(set_code="ÉON", metric="C1-001", collector_number="001")
    r = adoption(q)
    assert r == adoption(q)
    assert (r.set_code, r.rows[0].collector_number, r.rows[0].value) == ("ÉON", "001", 20)


def test_weekly_missing() -> None:
    r = adoption(SetQuery(set_code="NOVA", metric="C2-001", end="2026-01-26"))
    assert [row.value for row in r.rows] == [13, None]
    assert r.rows[1].status == "missing"
    assert (
        growth(Growth(set_code="NOVA", previous="2026-01-12", current="2026-01-19")).change_pp
        is None
    )
    with pytest.raises(ValidationError):
        Growth(set_code="NOVA", current="2026-01-12", previous="2026-01-19")


def test_ranking_and_signed_change() -> None:
    r = adoption(
        CardQuery(set_code="NOVA", metric="C1-002", start="2026-01-05", period="total", top=1)
    )
    assert [(row.collector_number, row.value) for row in r.rows] == [("007", 160)]
    change = growth(Growth(set_code="NOVA", previous="2026-01-05", current="2026-01-12"))
    assert change.contributions_pp == {"007": 4, "012": -1}
    assert change.change_pp == 3
