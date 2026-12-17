"""Fictional weekly counts only. No external data access."""

from typing import get_args

from .contracts import PRINTINGS, Adoption, CardQuery, Change, Growth, Row, SetQuery, Week

SOURCE = "fictional-v1"
# Each observed week has 100 eligible decks and 1000 known-set copies.
# Set decks and printing (including decks, copies). Other sets supply the balance.
DATA = {
    "2026-01-05": {
        "NOVA": (40, {"007": (30, 60), "012": (20, 40)}),
        "ÉON": (15, {"001": (15, 30)}),
    },
    "2026-01-12": {
        "NOVA": (50, {"007": (40, 100), "012": (15, 30)}),
        "ÉON": (20, {"001": (20, 50)}),
    },
}


def adoption(q: SetQuery | CardQuery) -> Adoption:
    copies = q.metric == "C1-002"
    weeks = [w for w in get_args(Week) if q.start <= w < q.end]
    windows = [weeks] if q.period == "total" else [[w] for w in weeks]
    numbers = [None]
    if isinstance(q, CardQuery):
        numbers = [q.collector_number] if q.collector_number else PRINTINGS[q.set_code]
    rows = []
    for window in windows:
        samples = [DATA[w][q.set_code] for w in window if w in DATA]
        group = []
        for n in numbers:
            a = b = value = None
            if samples:
                if n:
                    a = sum(cards[n][int(copies)] for _, cards in samples)
                elif q.metric == "C2-002":
                    a = sum(count for count, _ in samples)
                else:
                    a = sum(c for _, cards in samples for _, c in cards.values())
                b = None if copies else len(samples) * (1000 if q.metric == "C2-001" else 100)
                value = a if copies else 100 * a / b
            group.append(
                Row(
                    start=window[0],
                    collector_number=n,
                    numerator=a,
                    denominator=b,
                    value=value,
                    status="available" if samples else "missing",
                )
            )
        group.sort(key=lambda r: (-(r.value or 0), r.collector_number or ""))
        rows.extend(group[: q.top] if isinstance(q, CardQuery) else group)
    return Adoption(
        source=SOURCE,
        set_code=q.set_code,
        metric=q.metric,
        unit="copies" if copies else "percent",
        rows=rows,
    )


def growth(q: Growth) -> Change:
    weeks = [q.previous, q.current]
    d = [1000 if w in DATA else None for w in weeks]
    parts = {}
    if all(d):
        before, after = [DATA[w][q.set_code][1] for w in weeks]
        parts = {n: (after[n][1] - before[n][1]) / 10 for n in before}
    return Change(
        source=SOURCE,
        **q.model_dump(),
        status="available" if parts else "missing",
        denominators=d,
        change_pp=sum(parts.values()) if parts else None,
        contributions_pp=parts,
        residual_pp=0 if parts else None,
    )
