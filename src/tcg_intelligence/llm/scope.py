"""Independent explicit constraints for the bounded fiction-2 question vocabulary."""

import re
from datetime import date, timedelta

from .analytics import KPI, demo, following, unit
from .simplified import V2

MONTHS = [
    "january",
    "february",
    "march",
    "april",
    "may",
    "june",
    "july",
    "august",
    "september",
    "october",
    "november",
    "december",
]
METRICS = {
    "usage_share": r"usage share|part d['’]utilisation",
    "penetration_rate": "penetration|pénétration",
    "inclusion_rate": "inclusion",
    "mean_copies_per_including_deck": "mean copies per including deck",
    "total_copies": "total copies|how many copies|number of copies",
    "top5_concentration": r"top[- ]?5 concentration",
}
NUMBERS = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten"]


def month_window(first: date, weekly: bool) -> tuple[date, date]:
    end = following(first, "month")
    if weekly:
        first += timedelta(days=-first.weekday() % 7)
        end += timedelta(days=-end.weekday() % 7)
    return first, end


def periods(text: str, series: str, growth: bool, monitoring: bool) -> tuple[date, date, str]:
    """Resolve approved expressions against the exclusive cohort boundary."""
    latest_week = re.search(r"latest (?:available )?week|dernière semaine disponible", text)
    latest_month = re.search(r"latest (?:available )?complete month", text)
    dates = [date.fromisoformat(x) for x in re.findall(r"\b\d{4}-\d\d-\d\d\b", text)]
    months = [date.fromisoformat(x + "-01") for x in re.findall(r"\b\d{4}-\d\d\b(?!-)", text)]
    named = re.findall(r"\b(" + "|".join(MONTHS) + r")\s+(?:(\d{1,2})\b,?\s*)?(\d{4})?\b", text)
    years = set(re.findall(r"\b\d{4}\b", text))
    for month, day, year in named:
        if not year and len(years) != 1:
            raise ValueError("Specify the year")
        (dates if day else months).append(
            date(int(year or next(iter(years))), MONTHS.index(month) + 1, int(day or 1))
        )
    weeks = re.findall(r"\b(\d{4})-w(\d\d)\b", text)
    if sum(map(bool, [latest_week, latest_month, dates, months, weeks])) != 1:
        raise ValueError("Specify one supported interval")
    if latest_week:
        dates = [demo.END - timedelta(days=7)]
    if latest_month:
        months = [(demo.END.replace(day=1) - timedelta(days=1)).replace(day=1)]
    if weeks:
        dates = [date.fromisocalendar(int(y), int(w), 1) for y, w in weeks]
    if growth:
        items = months or dates
        if len(items) != 2 or series != "total":
            raise ValueError("Specify two comparison starts")
        return *items, "month" if months else "week"
    if months:
        if len(months) != 1 or monitoring:
            raise ValueError("Specify a single supported month")
        return *month_window(months[0], series == "week"), series
    if len(dates) == 2 and not monitoring and not weeks:
        if re.search(r"\b(through|inclusive|between|versus|vs|and)\b", text):
            raise ValueError("Specify exclusive end")
        return *dates, series
    if len(dates) != 1:
        raise ValueError("Specify one week or explicit range")
    start = dates[0]
    weekly = monitoring or latest_week or weeks or re.search(r"\b(week|semaine)\b", text)
    if weekly and start.weekday():
        raise ValueError("Specify a Monday")
    return start, start + timedelta(days=7 if weekly else 1), series


def constraints(question: str, printings: set, names: dict) -> tuple[str, dict]:
    text = question.casefold()
    if re.search(
        r"\b(sales|stock|inventory|ventes|price|daily|quarter|yesterday|today|recent|last|next|bottom|excluding|except|or)\b",
        text,
    ):
        raise ValueError("Unsupported or ambiguous scope")
    metrics = [m for m, p in METRICS.items() if re.search(p, text)]
    if len(metrics) != 1:
        raise ValueError("Specify one supported KPI")
    metric = metrics[0]
    growth = bool(re.search("contribut|growth|change|compare", text))
    forecast = "forecast" in text
    anomaly = "anomal" in text
    weekly = bool(re.search("weekly|weeks starting|hebdomadaire", text))
    monthly = "monthly" in text
    if sum([growth, forecast, anomaly]) > 1 or weekly and monthly:
        raise ValueError("Specify one intent")
    series = "week" if weekly else "month" if monthly else "total"
    a, b, period = periods(text, series, growth, forecast or anomaly)
    if not forecast and not demo.START <= a < b <= demo.END:
        raise ValueError("Outside cohort")
    if growth and following(b, period) > demo.END:
        raise ValueError("Incomplete comparison period")
    codes = set(re.findall(r"\b[Ff]\d+\b", question))
    if len(codes) > 1 or not codes.issubset(demo.CODES):
        raise ValueError("Specify one exact set")
    code = next(iter(codes), None)
    unquoted = re.sub(r'"[^"]+"', "", question)
    numbers = re.findall(
        r"(?:\b[Pp]rinting\s+|\bcollector number\s+|#|\bF\d{2}\s+)(?!\d{4}-)([\w-]*\d[\w-]*)\b",
        unquoted,
    )
    if code:
        numbers.extend(
            n
            for s, n in printings
            if s == code
            and not n.isdecimal()
            and re.search(r"(?<!\w)" + re.escape(n) + r"(?!\w)", unquoted)
        )
    quoted = re.findall(r'"([^"]+)"', question)
    if quoted:
        matches = {(s, n) for s, n in names.get(quoted[0], ()) if not code or code == s}
        if len(quoted) != 1 or len(matches) != 1:
            raise ValueError("Specify a unique printing")
        ((code, number),) = matches
        numbers.append(number)
    number = next(iter(numbers), None)
    if len(set(numbers)) > 1 or number and (code, number) not in printings:
        raise ValueError("Unknown or ambiguous printing")
    bound = re.findall(
        r"\b(?:top|which)\s*(\d+|" + "|".join(NUMBERS) + r")\b",
        text.replace("top5 concentration", "concentration").replace(
            "top 5 concentration", "concentration"
        ),
    )
    if len(bound) > 1:
        raise ValueError("Specify one limit")
    top = (int(bound[0]) if bound[0].isdigit() else NUMBERS.index(bound[0])) if bound else None
    if (
        not bound
        and re.search(r"\b(rank|ranking|top|classement)\b", text)
        and metric != "top5_concentration"
    ):
        raise ValueError("Specify top N")
    card = KPI[metric].startswith("C1")
    if (
        card
        and re.search(r"\b(sets|expansions)\b", text)
        and not re.search(r"\b(cards|printings)\b", text)
    ):
        raise ValueError("Set scope conflicts with KPI")
    if anomaly and (
        "isolation forest" in text
        and "mad" in text
        or re.search(r"\busing\s+(?!median|isolation forest)", text)
    ):
        raise ValueError("Specify one supported anomaly method")
    if (number or re.search(r"\b(cards?|printings?)\b", text)) and not card and not growth:
        raise ValueError("Card scope conflicts with KPI")
    args = {"set_code": code, "metric": metric}
    if growth or forecast or anomaly:
        if number or series != "total" or top is not None and not (growth and top == 5):
            raise ValueError("Unsupported comparison or monitoring scope")
        if growth:
            if metric != "usage_share":
                raise ValueError("Growth requires usage share")
            name = "explain_set_growth"
            args = {"set_code": code, "previous": str(a), "current": str(b), "period": period}
        elif forecast:
            name = "get_set_forecast"
            args.update(target_week=str(a))
        else:
            name = "get_set_anomalies"
            args.update(
                week=str(a),
                method="Isolation Forest" if "isolation forest" in text else "Median / MAD",
            )
    else:
        name = "query_card_adoption" if card else "query_set_adoption"
        args.update(start=str(a), end=str(b), period=period)
        if card:
            args.update(collector_number=number)
        if top is not None:
            args.update(mode="ranking", top=top)
        elif series != "total":
            args.update(mode="time_series")
    return name, V2[name].model_validate(args).model_dump()


def verify(name: str, args: dict, result: object, printings: set) -> None:
    metric = args.get("metric", "usage_share")
    if (result.tool, result.filters, result.metric, result.metric_id, result.unit) != (
        name,
        args,
        metric,
        KPI[metric],
        unit(metric),
    ):
        raise ValueError("Evidence metadata mismatch")
    rows = result.rows
    code = args["set_code"]
    ranking = args.get("mode") == "ranking"
    if ranking:
        keys = [(r.set_code, r.collector_number) for r in rows]
        population = (
            {p for p in printings if not code or p[0] == code}
            if "collector_number" in args
            else {(s, None) for s in demo.CODES}
        )
        if (
            len(keys) != min(args["top"], len(population))
            or len(set(keys)) != len(keys)
            or not set(keys) <= population
        ):
            raise ValueError("Incomplete or invalid ranked population")
        if rows != sorted(
            rows,
            key=lambda r: (r.value is None, -(r.value or 0), r.set_code, r.collector_number or ""),
        ):
            raise ValueError("Incorrect ordering")
    elif any(
        (r.set_code, r.collector_number) != (code, args.get("collector_number")) for r in rows
    ):
        raise ValueError("Wrong entity")
    period = args.get("period", "week")
    if "start" in args:
        start, end = args["start"], args["end"]
        expected = [(start, end)] * (len(rows) if ranking else 1)
        if period != "total":
            expected = []
            while start < end:
                stop = str(following(date.fromisoformat(start), period))
                expected.append((start, stop))
                start = stop
    else:
        starts = [args[k] for k in ("previous", "current", "target_week", "week") if k in args]
        expected = [(s, str(following(date.fromisoformat(s), period))) for s in starts]
        if (
            result.forecast
            and result.forecast.target_week != starts[0]
            and (result.status != "unavailable" or any(r.value is not None for r in rows))
        ):
            raise ValueError("Wrong forecast target")
        if result.anomaly and result.anomaly.method != args["method"]:
            raise ValueError("Wrong anomaly method")
    if [(r.start, r.end_exclusive) for r in rows] != expected or len(result.coverage) != (
        1 if ranking else len(expected)
    ):
        raise ValueError("Missing or unexpected observation periods")
    if "start" in args:
        count = sum(r.value is not None for r in rows)
        status = "unavailable" if not count else "available" if count == len(rows) else "partial"
        if status != result.status or any(
            (r.value is None) != (r.status in ("undefined", "unavailable")) for r in rows
        ):
            raise ValueError("Inconsistent missing evidence")
