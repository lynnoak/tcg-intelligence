"""Supervised analytical contracts and bounded views over verified dashboard snapshots."""

from datetime import date, timedelta
from functools import partial
from types import MappingProxyType
from typing import Annotated, Literal, Self, get_args
from uuid import uuid4

from pydantic import Field, model_validator

from tcg_intelligence.metrics.adoption import _row
from tcg_intelligence.metrics.intelligence import entities, explain_set_growth, quality
from tcg_intelligence.ml.anomaly_artifacts import detect_set_anomalies
from tcg_intelligence.ml.artifacts import forecast_set_adoption, read
from tcg_intelligence.pipeline import dashboard_demo as demo
from tcg_intelligence.storage.artifact_reader import ArtifactBatch
from tcg_intelligence.storage.mongodb import MongoDatabase

from .contracts import Contract
from .registry import Tool, parameters_from_contract

KPI = {
    "penetration_rate": "C2-002",
    "usage_share": "C2-001",
    "top5_concentration": "ADOPT-02",
    "inclusion_rate": "C1-001",
    "total_copies": "C1-002",
    "mean_copies_per_including_deck": "C1-003",
}
SetMetric = Literal["penetration_rate", "usage_share", "top5_concentration"]
CardMetric = Literal["inclusion_rate", "total_copies", "mean_copies_per_including_deck"]
Identifier = Annotated[str, Field(min_length=1, max_length=64, pattern=r"^\S+$")]
VERSION = "2.0"


def boundary(value: str, period: str) -> date:
    d = date.fromisoformat(value)
    if str(d) != value or period == "week" and d.weekday() or period == "month" and d.day != 1:
        raise ValueError("Use ISO dates and Monday or month-start boundaries.")
    return d


def following(d: date, period: str) -> date:
    return (
        d + timedelta(days=7)
        if period == "week"
        else (d.replace(day=28) + timedelta(days=4)).replace(day=1)
    )


class Query(Contract):
    mode: Literal["single_entity", "ranking", "time_series"] = "single_entity"
    set_code: Identifier | None = None
    start: str
    end: str = Field(description="Exclusive UTC date")
    period: Literal["total", "week", "month"] = "total"
    top: int = Field(default=5, ge=1, le=20)

    @model_validator(mode="after")
    def scope(self) -> Self:
        a, b = boundary(self.start, self.period), boundary(self.end, self.period)
        if a >= b:
            raise ValueError("Empty or reversed range.")
        ranking = self.mode == "ranking"
        if (self.mode == "time_series") != (self.period != "total"):
            raise ValueError("Only time_series uses week or month.")
        if not ranking and (not self.set_code or self.top != 5):
            raise ValueError("Require one set and omit top outside rankings.")
        if isinstance(self, CardRequest):
            if ranking == bool(self.collector_number):
                raise ValueError("Rank all eligible printings or select one exact printing.")
        elif ranking and self.set_code:
            raise ValueError("Set ranking cannot preselect a set.")
        if self.mode == "time_series":
            for _ in range(20):
                if a >= b:
                    break
                a = following(a, self.period)
            if a < b:
                raise ValueError("Maximum 20 periods.")
        return self


class SetRequest(Query):
    metric: SetMetric


class CardRequest(Query):
    metric: CardMetric
    collector_number: Identifier | None = Field(
        None, description="Exact string with leading zeros. Omit for ranking."
    )


class GrowthRequest(Contract):
    set_code: Identifier
    previous: str
    current: str
    period: Literal["week", "month"] = "week"

    @model_validator(mode="after")
    def ordered(self) -> Self:
        if boundary(self.previous, self.period) >= boundary(self.current, self.period):
            raise ValueError("Expected increasing period starts.")
        return self


class ForecastRequest(Contract):
    set_code: Identifier
    metric: Literal["penetration_rate", "usage_share"]
    target_week: str

    @model_validator(mode="after")
    def monday(self) -> Self:
        boundary(self.target_week, "week")
        return self


class AnomalyRequest(Contract):
    set_code: Identifier
    metric: SetMetric
    week: str
    method: Literal["Median / MAD", "Isolation Forest"] = "Median / MAD"

    @model_validator(mode="after")
    def monday(self) -> Self:
        boundary(self.week, "week")
        return self


class Coverage(Contract):
    events: int
    eligible_decks: int
    decklist_coverage: float | None
    structural_coverage: float | None
    status: str


class Observation(Contract):
    set_code: str
    start: str
    end_exclusive: str
    value: float | None
    status: str
    collector_number: str | None = None
    numerator: int | None = None
    denominator: int | None = None


class Contribution(Contract):
    collector_number: str
    contribution_pp: float


class GrowthDetails(Contract):
    change_pp: float | None
    contributors: list[Contribution] = Field(max_length=5)
    other_pp: float | None


class ForecastDetails(Contract):
    forecast_origin: str
    origin_week: str
    target_week: str
    method: str
    family: Literal["baseline", "experimental"]
    selected: bool
    final_mae_pp: float | None
    evaluated_rows: int
    uncertainty: str
    reason: str | None


class Assessment(Contract):
    method: str
    score: float | None
    median: float | None
    reference_weeks: list[str]
    metric_status: str
    method_status: str
    assessment: Literal["normal", "flagged", "unassessable"]


class Result(Contract):
    execution_id: str = Field(default_factory=lambda: uuid4().hex)
    tool: str
    version: str = VERSION
    dataset: str
    acquisition: str
    batch_id: str
    metric: SetMetric | CardMetric
    metric_id: str
    unit: Literal["proportion", "copies", "copies_per_deck"]
    filters: dict
    status: str
    coverage: list[Coverage] = Field(max_length=20)
    rows: list[Observation] = Field(max_length=20)
    limitations: str
    growth: GrowthDetails | None = None
    forecast: ForecastDetails | None = None
    anomaly: Assessment | None = None
    evaluation_sha256: str | None = None

    @model_validator(mode="after")
    def consistent(self) -> Self:
        if self.metric_id != KPI[self.metric] or self.unit != unit(self.metric):
            raise ValueError("Metric or unit mismatch")
        if self.version != VERSION or self.dataset != "fiction-2" or self.acquisition != demo.RUN2:
            raise ValueError("Unexpected analytical evidence identity")
        contracts = {name: contract for name, contract, _ in SPECS}
        if self.tool not in contracts:
            raise ValueError("Unknown evidence type")
        request = contracts[self.tool].model_validate(self.filters)
        if getattr(request, "metric", "usage_share") != self.metric:
            raise ValueError("Evidence does not match the requested metric")
        if (self.growth is not None, self.forecast is not None, self.anomaly is not None) != (
            isinstance(request, GrowthRequest),
            isinstance(request, ForecastRequest),
            isinstance(request, AnomalyRequest),
        ):
            raise ValueError("Unexpected evidence details")
        if self.status == "available" and not self.rows:
            raise ValueError("Missing evidence")
        return self


class MonitorResult(Result):
    """Interactive evidence extension. Historical V2 records omit the threshold."""

    threshold: float | None


def unit(metric: str) -> str:
    return {"total_copies": "copies", "mean_copies_per_including_deck": "copies_per_deck"}.get(
        metric, "proportion"
    )


def coverage(raw: dict) -> dict:
    return {k: raw[k] for k in Coverage.model_fields}


def identity(snapshot: dict) -> dict:
    if snapshot.get("origin") == "synthetic" and snapshot["filters"]["acquisition_id"] == demo.RUN2:
        dataset = "fiction-2"
    elif snapshot.get("origin") == "real" and snapshot.get("policy") == "real_local_research":
        dataset = "portfolio-v1"
    else:
        raise ValueError("Unapproved cohort")
    return {
        "dataset": dataset,
        "acquisition": snapshot["filters"]["acquisition_id"],
        "batch_id": snapshot["batch_id"],
    }


def observation(p: dict, row: dict) -> dict:
    return {
        "start": p["start"],
        "end_exclusive": p["end_exclusive"],
        **{k: v for k, v in row.items() if k not in ("unit", "metric_id")},
    }


def project(snapshot: dict, q: Query | GrowthRequest) -> dict:
    """Project an already authorized snapshot. Reuse the canonical KPI row calculation."""
    common = identity(snapshot)
    if isinstance(q, GrowthRequest):
        data = explain_set_growth(snapshot, q.set_code, q.previous, q.current)
        return {
            **common,
            "rows": [observation(p, p["share"]) for p in data["comparison"]],
            "coverage": [coverage(p["quality"]) for p in data["comparison"]],
            "status": data["status"],
            "growth": {k: data[k] for k in GrowthDetails.model_fields},
            "limitations": "Signed percentage points reconcile usage shares. No causal inference.",
        }
    card = isinstance(q, CardRequest)
    keys = (
        entities(snapshot, card, q.set_code)
        if q.mode == "ranking"
        else [(q.set_code, q.collector_number if card else None)]
    )
    rows = []
    samples = []
    for p in snapshot["periods"]:
        samples.append(coverage(quality(p)))
        ranked = [_row(KPI[q.metric], p["counts"], *key) for key in keys]
        ranked.sort(
            key=lambda r: (
                r["value"] is None,
                -(r["value"] or 0),
                r["set_code"],
                r["collector_number"] or "",
            )
        )
        rows.extend(observation(p, r) for r in ranked[: q.top])
    count = sum(r["value"] is not None for r in rows)
    status = "unavailable" if not count else "available" if count == len(rows) else "partial"
    return {
        **common,
        "rows": rows,
        "coverage": samples,
        "status": status,
        "limitations": "Recorded competitive deck usage only. No sales, inventory, ownership or print-run inference.",
    }


def model_view(q: ForecastRequest | AnomalyRequest, *, include_threshold: bool = False) -> dict:
    metric = KPI[q.metric]
    if isinstance(q, ForecastRequest):
        r = forecast_set_adoption(q.set_code, metric)
        report = read(demo.directory(v2=True) / "evaluation.json")[metric]
        summary = next((x for x in report["final"]["metrics"] if x["method"] == r["method"]), {})
        week = q.target_week
        matched = week == r["target_week"]
        status = r["status"] if matched else "unavailable"
        value = r["prediction"] if matched and status == "available" else None
        details = {
            "forecast": {
                **{
                    k: r[k]
                    for k in (
                        "forecast_origin",
                        "origin_week",
                        "target_week",
                        "method",
                        "uncertainty",
                        "reason",
                    )
                },
                "family": "baseline"
                if r["method"] in ("Last Value", "Three-week Moving Average")
                else "experimental",
                "selected": report["selected"] == r["method"],
                "final_mae_pp": summary.get("mae_pp"),
                "evaluated_rows": summary.get("available", 0),
            }
        }
        limit = "Frozen synthetic forecast only. No live prediction or guarantee."
        if not matched:
            limit += " Requested target absent. Metadata describes the stored target."
    else:
        week = q.week
        (r,) = detect_set_anomalies(set_code=q.set_code, week=week, method=q.method)
        x = r["metrics"][metric]
        status = r["status"]
        value = x["current"]
        details = {
            "anomaly": {
                "method": q.method,
                "score": r.get("score"),
                "median": x["median"],
                "reference_weeks": x["reference_weeks"],
                "metric_status": x["status"],
                "method_status": status,
                "assessment": {"normal": "normal", "adoption anomaly": "flagged"}.get(
                    status, "unassessable"
                ),
            }
        }
        if include_threshold:
            details["threshold"] = r.get("threshold")
        limit = "Method assessment applies to the set-week. Metric context is separate. Scores are not probabilities."
    if r["dataset"] != "fiction-2" or r["acquisition"] != demo.RUN2:
        raise ValueError("Unexpected analytical artifact")
    return {
        **details,
        **{k: r[k] for k in ("dataset", "acquisition", "batch_id", "evaluation_sha256")},
        "status": status,
        "rows": [
            {
                "set_code": q.set_code,
                "start": week,
                "end_exclusive": str(following(date.fromisoformat(week), "week")),
                "value": value,
                "status": status,
            }
        ],
        "coverage": [coverage(r["coverage"])],
        "limitations": limit,
    }


class Analytics:
    """One trusted synthetic session. No model-supplied paths or database names."""

    def __init__(self, db: MongoDatabase, batch: ArtifactBatch) -> None:
        self.db = db
        self.batch = batch
        self.printings = set(
            entities(demo.load_snapshot(db, batch, "week", demo.START, demo.END, v2=True), True)
        )

    def execute(self, name: str, q: Contract, *, include_threshold: bool = False) -> Result:
        if q.set_code and q.set_code not in demo.CODES:
            raise ValueError("Unknown set")
        if (
            isinstance(q, CardRequest)
            and q.collector_number
            and (q.set_code, q.collector_number) not in self.printings
        ):
            raise ValueError("Unknown recorded printing")
        if isinstance(q, (ForecastRequest, AnomalyRequest)):
            if isinstance(q, AnomalyRequest) and not str(demo.START) <= q.week < str(demo.END):
                raise ValueError("Outside monitoring cohort")
            data = model_view(q, include_threshold=include_threshold)
        else:
            if isinstance(q, GrowthRequest):
                a, b = (
                    date.fromisoformat(q.previous),
                    following(date.fromisoformat(q.current), q.period),
                )
            else:
                a, b = date.fromisoformat(q.start), date.fromisoformat(q.end)
            if not demo.START <= a < b <= demo.END:
                raise ValueError("Outside approved observation range")
            snapshot = demo.load_snapshot(self.db, self.batch, q.period, a, b, v2=True)
            data = project(snapshot, q)
            if isinstance(q, Query) and q.mode == "ranking":
                population = set(entities(snapshot, isinstance(q, CardRequest), q.set_code))
                returned = {(r["set_code"], r.get("collector_number")) for r in data["rows"]}
                if not returned <= population or len(returned) != min(q.top, len(population)):
                    raise ValueError("Invalid snapshot ranking population")
        if data["batch_id"] != self.batch.batch_id or data["dataset"] != "fiction-2":
            raise ValueError("Batch mismatch")
        metric = "usage_share" if isinstance(q, GrowthRequest) else q.metric
        output = MonitorResult if include_threshold and isinstance(q, AnomalyRequest) else Result
        return output(
            tool=name,
            metric=metric,
            metric_id=KPI[metric],
            unit=unit(metric),
            filters=q.model_dump(),
            **data,
        )


SPECS = (
    (
        "query_set_adoption",
        SetRequest,
        "Set adoption. Penetration counts decks, usage share counts copies. Omit set_code to rank sets.",
    ),
    (
        "query_card_adoption",
        CardRequest,
        "Played printing inclusion or copies. For ranking omit collector_number and optionally filter set_code.",
    ),
    (
        "explain_set_growth",
        GrowthRequest,
        "Decompose usage share change by printing between two period starts.",
    ),
    ("get_set_forecast", ForecastRequest, "Look up a frozen one-week forecast by target Monday."),
    (
        "get_set_anomalies",
        AnomalyRequest,
        "Inspect set anomaly assessment and metric reference for a Monday.",
    ),
)


def definitions(session: Analytics, *, include_threshold: bool = False) -> MappingProxyType:
    tools = {}
    for name, contract, description in SPECS:
        metrics = (
            get_args(contract.model_fields["metric"].annotation)
            if contract != GrowthRequest
            else ("usage_share",)
        )
        extended = include_threshold and contract is AnomalyRequest
        tools[name] = Tool(
            name,
            description,
            description,
            contract,
            MonitorResult if extended else Result,
            partial(session.execute, name, include_threshold=True)
            if extended
            else partial(session.execute, name),
            tuple(KPI[m] for m in metrics),
            version=VERSION,
            access="verified synthetic read only",
            status="production adapter",
        )
    return MappingProxyType(tools)


def schemas() -> dict:
    return {
        "version": VERSION,
        "output": Result.model_json_schema(),
        "tools": [
            {
                "type": "function",
                "function": {
                    "name": name,
                    "description": description,
                    "parameters": parameters_from_contract(contract),
                },
            }
            for name, contract, description in SPECS
        ],
    }
