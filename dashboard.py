"""Local read-only adoption explorer."""

import json
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st
from pymongo.errors import PyMongoError

from tcg_intelligence.config import Settings
from tcg_intelligence.entities import Catalog, fictional, normalized
from tcg_intelligence.metrics.intelligence import entities, explain_set_growth, quality, values
from tcg_intelligence.pipeline import private_analytics as private
from tcg_intelligence.pipeline.dashboard_demo import (
    END,
    RELEASES,
    RUN,
    RUN2,
    START,
    directory,
    evidence,
    load_snapshot,
)
from tcg_intelligence.pipeline.research import END as REAL_END
from tcg_intelligence.pipeline.research import START as REAL_START
from tcg_intelligence.pipeline.research import paths
from tcg_intelligence.storage.business_target import open_business_database
from tcg_intelligence.storage.portfolio_evidence import read_portfolio
from tcg_intelligence.storage.retention import RESEARCH

LABELS = {
    "C2-002": "Penetration",
    "C2-001": "Usage share",
    "ADOPT-02": "Top-5 concentration",
    "C1-001": "Inclusion",
    "C1-002": "Copies",
    "C1-003": "Mean copies when included",
}
TEAL = "#007F79"
BLUE = "#4059A9"


@st.cache_resource(show_spinner="Verifying synthetic evidence…")
def cohort(v2: bool) -> tuple:
    return evidence(directory(v2=v2), v2=v2)


@st.cache_data(max_entries=20, show_spinner="Reading published observations…")
def fetch(period: str, start: date, end: date, v2: bool) -> dict:
    _, batch = cohort(v2)
    with open_business_database(Settings()) as main:
        return load_snapshot(main, batch, period, start, end, v2=v2)


@st.cache_data(show_spinner="Verifying private cohort evidence...")
def private_coverage(identity: dict) -> dict:
    manifest, batch = read_portfolio(paths(Settings())[0])
    if manifest.context != "real" or batch.batch_id != identity["batch_id"]:
        raise ValueError("Unexpected private batch.")
    return batch.batch.portfolio_coverage


@st.cache_data(max_entries=20, show_spinner="Reading private observations...")
def private_fetch(identity: dict, period: str, start: date, end: date) -> dict:
    return private.load_private(
        Settings(), identity, private_coverage(identity), period, start, end
    )


def _label(key: tuple) -> str:
    return " · ".join(filter(None, key))


def _row(p: dict, key: tuple) -> dict:
    data = values(p, key)
    if p.get("release_dates", RELEASES).get(key[0], date.min) >= date.fromisoformat(
        p["end_exclusive"]
    ):
        data = dict.fromkeys(data)
    return {LABELS[k]: v for k, v in data.items()}


def _percent(v: float | None) -> str:
    return "—" if v is None else f"{v:.1%}"


def _growth(snapshot: dict, code: str, catalog: Catalog) -> None:
    st.subheader("What changed in usage share?")
    release = snapshot.get("release_dates", RELEASES).get(code, date.min)
    periods = snapshot["periods"]
    if len(periods) < 2:
        st.info("Select at least two periods.")
        return
    ends = {p["start"]: p["end_exclusive"] for p in periods}
    starts = list(ends)
    a, b = st.columns(2)
    current = b.selectbox("Current UTC period", starts[1:], index=len(starts) - 2)
    previous = a.selectbox(
        "Previous UTC period", starts[: starts.index(current)], index=starts.index(current) - 1
    )
    result = explain_set_growth(snapshot, code, previous, current)
    for col, p in zip((a, b), result["comparison"]):
        share = p["share"]
        col.caption(
            f"Until {p['end_exclusive']} exclusive · {share['numerator']:,} / {share['denominator']:,} attributed copies · "
            + (
                _percent(share["value"])
                if release < date.fromisoformat(p["end_exclusive"])
                else "Pre-release"
            )
            + " · "
            + p["quality"]["status"]
        )
    if result["change_pp"] is None or release >= date.fromisoformat(ends[previous]):
        st.info("Comparison unavailable due to release timing or missing copy denominator.")
        return
    _growth_chart(code, result, catalog)


def _growth_chart(code: str, result: dict, catalog: Catalog | None = None) -> None:
    st.metric("Usage share change", f"{result['change_pp']:+.3f} pp")
    labels = [
        catalog.label(code, r["collector_number"])
        if catalog
        else f"{code} / {r['collector_number']} | {fictional(code, r['collector_number'])}"
        for r in result["contributors"]
    ] + ["Other Cards"]
    amounts = [r["contribution_pp"] for r in result["contributors"]] + [result["other_pp"]]
    fig = px.bar(
        x=amounts,
        y=labels,
        orientation="h",
        text=[f"{v:+.3f}" for v in amounts],
        labels={"x": "Contribution (percentage points)", "y": ""},
    )
    fig.update_traces(marker_color=[TEAL if v >= 0 else "#BD5144" for v in amounts])
    st.plotly_chart(fig.update_yaxes(autorange="reversed"))
    st.caption(
        "Arithmetic contributions by absolute size, including departures. This comparison does not establish cause."
    )


def forecast_text(value: float | None, latest: float | None) -> str:
    if value is None:
        return "Insufficient history"
    return f"{value:.2%}" + (f" ({(value - latest) * 100:+.2f} pp)" if latest is not None else "")


def research_forecast(row: dict, series: list, watch: list, report: dict, names: dict) -> None:
    import plotly.graph_objects as go

    from tcg_intelligence.ml.forecasting import LAST, MEAN, RIDGE

    target = row["target"]
    chosen = report["selected"]
    q = row["coverage"]
    st.caption(
        f"Latest week {row['origin_week']} through Dec 6 · Historical origin {row['forecast_origin']} · Target Dec 7–13, 2026 UTC"
    )
    st.caption(
        f"Latest sample · {q['events']} tournaments · {q['eligible_decks']} eligible decks · {_percent(q['decklist_coverage'])} lists · {_percent(q['structural_coverage'])} structurally eligible"
    )
    st.subheader(f"{names.get(row['set_code'], row['set_code'])} · {LABELS[target]}")
    cols = st.columns(4)
    cols[0].metric("Latest observation", _percent(row["latest"]))
    for col, method, label in zip(
        cols[1:],
        (LAST, MEAN, RIDGE),
        ("Last value", "Three-week mean", "Experimental Ridge"),
        strict=True,
    ):
        val = row["references"][method]
        col.metric(
            label,
            _percent(val) if val is not None else "Unavailable",
            f"{100 * (val - row['latest']):+.2f} pp"
            if val is not None and row["latest"] is not None
            else None,
        )
    if row["reference_reason"]:
        st.warning(row["reference_reason"])
    if chosen and row["calendar_estimate"] is not None:
        st.info(
            f"Development selection · {chosen} · {forecast_text(row['calendar_estimate'], row['latest'])}. Retrospective only."
        )
    else:
        st.info("No eligible selected estimate. " + report["reason"])
    fig = go.Figure()
    fig.add_scatter(
        x=[r["start"] for r in series],
        y=[r["observed"][target] if r["availability"] != "unknown" else None for r in series],
        mode="lines+markers",
        connectgaps=False,
        name="Observed",
        line_color=TEAL,
    )
    for method, symbol, color in [
        (LAST, "square", BLUE),
        (MEAN, "diamond", "#B45E24"),
        (RIDGE, "cross", "#834BBF"),
        ("Selected", "circle-open", "#202938"),
    ]:
        value = row["calendar_estimate"] if method == "Selected" else row["references"][method]
        if value is not None:
            fig.add_scatter(
                x=[row["target_week"]],
                y=[value],
                mode="markers",
                name=method,
                marker={
                    "symbol": symbol,
                    "size": 23 if method == "Selected" else 11,
                    "color": color,
                    "line_width": 2,
                },
            )
    fig.update_layout(
        height=330, legend_orientation="h", margin={"t": 15, "b": 10}, yaxis_tickformat=".1%"
    )
    st.plotly_chart(fig)
    st.subheader("Forecast watchlist")
    st.caption(
        f"{sum(r['calendar_estimate'] is not None for r in watch)} of {len(watch)} sets have a development-selected estimate. References are unvalidated for prospective use."
    )
    st.caption(
        "Historical estimates and change from the latest week. Alphabetical order. Last Value always implies zero change."
    )
    if any(v is not None for r in watch for v in r["references"].values()):
        st.dataframe(
            [
                {
                    "Set": r["set_code"] + " · " + names.get(r["set_code"], "Source code only"),
                    "Observed": _percent(r["latest"])
                    if r["latest"] is not None
                    else "No observation",
                    **{
                        m: forecast_text(r["references"][m], r["latest"])
                        for m in (LAST, MEAN, RIDGE)
                    },
                    "Selection": chosen
                    if r["calendar_estimate"] is not None
                    else (r["reference_reason"] or "Selection unavailable"),
                }
                for r in sorted(watch, key=lambda x: x["set_code"])
            ],
            hide_index=True,
        )
    else:
        st.warning("No forecast has sufficient prior observations.")
    with st.expander("Forecast evidence and availability"):
        paired = report["development"]["metrics"][0]["weeks"]
        st.write(
            f"{row['training']} training rows · {paired}/3 paired development origins required. Ridge requires 30 rows across at least three weeks. Selection requires two weekly wins, 5% lower MAE and no RMSE increase over the best baseline."
        )
        st.write(report["reason"])
        st.caption(
            "Last Value requires one eligible week. The moving average requires three consecutive eligible weeks. Strict forecasts unavailable because acquisition followed the cutoff."
        )
        st.dataframe(
            [
                {
                    "Week": r["start"],
                    "Availability": r["availability"].replace("_", " "),
                    "Release": r["release_date"] or "No verified date",
                    "Coverage": r["observed"]["status"],
                    "Decklists": _percent(r["observed"]["decklist_coverage"]),
                    "Eligible decks": r["observed"]["eligible_decks"],
                }
                for r in series
            ],
            hide_index=True,
        )


def predictive(
    identity: dict | None = None, names: dict | None = None, catalog: Catalog | None = None
) -> None:
    from tcg_intelligence.ml.artifacts import read, verify

    real = identity is not None
    names = names or {}
    path = paths(Settings())[1] if real else directory(v2=True)
    if not real:
        st.sidebar.caption(f"fiction-2 / {RUN2}")
    try:
        if real:
            path = private.verify_outputs(Settings(), identity)
        else:
            verify(path)
        forecasts = read(path / "forecasts.json")
        history = read(path / "weekly.json")
        evaluation = read(path / "evaluation.json")
    except (OSError, ValueError, KeyError):
        st.warning(
            "Forecast artifacts unavailable or stale. Run the matching offline build in docs/dashboard.md."
        )
        return
    if real:
        st.warning(
            "Repeated retrospective experiment after catalog enrichment. No independent new holdout. Acquisition occurred after the December 7 cutoff. No point-in-time forecast is available. Model evaluation assumes earlier tournament weeks were immediately observable."
        )
    else:
        st.caption(
            "Synthetic weekly forecasts and anomaly monitoring for fiction-2. These results provide no evidence of real market accuracy."
        )
    forecast_tab, monitor_tab, score_tab = st.tabs(
        ["Forecast", "Anomaly Detection", "Model Evaluation"]
    )
    with forecast_tab:
        a, b = st.columns(2)
        target = a.selectbox(
            "KPI", ["C2-002", "C2-001"], format_func=lambda t: f"{LABELS[t]} ({t})"
        )
        watch = [r for r in forecasts if r["target"] == target]
        options = sorted([r["set_code"] for r in watch], key=lambda c: (c not in names, c))
        code = b.selectbox(
            "Expansion set",
            options,
            format_func=lambda c: f"{c} | {names[c]}" if c in names else c,
            key=f"forecast-{real}",
        )
        row = next(r for r in watch if r["set_code"] == code)
        report = evaluation[target]
        series = [r for r in history if r["set_code"] == code]
        if real:
            research_forecast(row, series, watch, report, names)
        else:
            st.subheader("Forecast")
            st.caption(
                f"Origin week {row['origin_week']} / Target week {row['target_week']} UTC / Cutoff {row['forecast_origin']} exclusive"
            )
            a, b, c = st.columns(3)
            a.metric("Last week", _percent(row["latest"]))
            b.metric(
                "Next week",
                _percent(row["prediction"]),
                f"{row['change_pp']:+.2f} pp" if row["change_pp"] else None,
            )
            if row["change_pp"] == 0:
                b.caption("Unchanged (0.00 pp)")
            c.metric("Method", row["method"] or "Unavailable")
            st.caption(f"Forecast {row['status']} {row['reason'] or ''} / Uncertainty unquantified")
            if real and row["calendar_estimate"] is not None:
                st.caption(
                    f"Calendar replay estimate {_percent(row['calendar_estimate'])} / {row['calendar_change_pp']:+.2f} pp. Historical simulation only."
                )
            if row["method"] == "Last Value":
                st.caption(
                    "Last Value repeats the prior week. All changes tie at zero, so the watchlist provides no growth ordering."
                )
            series = [r for r in history if r["set_code"] == code]
            fig = px.line(
                x=[r["start"] for r in series],
                y=[r["observed"][target] for r in series],
                markers=True,
                labels={"x": "UTC week", "y": LABELS[target]},
                color_discrete_sequence=[TEAL],
            )
            fig.update_traces(connectgaps=False, name="Observed", showlegend=True)
            sparse = [
                r
                for r in series
                if r["observed"]["status"] == "insufficient" and r["observed"][target] is not None
            ]
            if sparse:
                fig.add_scatter(
                    x=[r["start"] for r in sparse],
                    y=[r["observed"][target] for r in sparse],
                    mode="markers",
                    marker={"symbol": "x", "size": 12, "color": "#9A6613"},
                    name="Insufficient coverage",
                )
            fig.update_layout(height=365)
            fig.update_layout(legend_orientation="h", legend_y=1.13)
            if row["prediction"] is not None:
                fig.add_scatter(
                    x=[row["origin_week"], row["target_week"]],
                    y=[row["latest"], row["prediction"]],
                    mode="lines+markers",
                    line={"dash": "dash", "color": "#BC5423"},
                    marker={"symbol": "diamond", "size": 10},
                    name="Forecast",
                )
            st.plotly_chart(fig.update_yaxes(tickformat=".1%"))
            st.subheader("Forecast watchlist")
            st.caption(
                "Sorted by predicted change in percentage points. Values and coverage are fractions. Incomplete share forecasts are never rescaled."
            )
            st.dataframe(
                pd.DataFrame(
                    [
                        {
                            k: r[k]
                            for k in (
                                "set_code",
                                "latest",
                                "prediction",
                                "change_pp",
                                "method",
                                "status",
                                "reason",
                            )
                        }
                        | {k: v for k, v in r["coverage"].items() if k != "status"}
                        | {"coverage": r["coverage"]["status"]}
                        for r in watch
                    ]
                ).sort_values(["change_pp", "set_code"], ascending=[False, True]),
                hide_index=True,
            )
    with score_tab:
        st.caption(f"Forecast evaluation / {LABELS[target]} / {target}")
        st.subheader("Model Evaluation")
        st.markdown(f"**{report['selected'] or 'Insufficient evidence'}** / {report['reason']}")
        st.caption(
            "Historical errors in percentage points. Direction and top-three overlap are fractions. MAE gain compares each method to Last Value. Growth ties use source code order. Final weeks were held out of model selection."
        )
        for phase in ("development", "final"):
            part = report[phase]
            st.markdown(
                "#### " + ("Development validation" if phase == "development" else "Final holdout")
            )
            summary = part["metrics"][0]
            st.caption(
                f"{summary['rows']} paired rows across {summary['sets']} sets and {summary['weeks']} weeks. Expanding training pool of {summary['train_min']} to {summary['train_max']} rows."
            )
            st.dataframe(
                [
                    {
                        "Method": m["method"],
                        "MAE (pp)": m["mae_pp"],
                        "RMSE (pp)": m["rmse_pp"],
                        "Direction": m["direction"],
                        "Top 3": m["top3"],
                        "MAE gain (pp)": m["gain_vs_last_pp"],
                        "Available": f"{m['available']}/{m['requested']}",
                    }
                    for m in part["metrics"]
                ],
                hide_index=True,
            )
            with st.expander("Weekly results / " + phase):
                st.dataframe(
                    [{"week": w, **r} for w, metrics in part["weekly"].items() for r in metrics],
                    hide_index=True,
                )
        with st.expander("Insufficient evidence and coverage"):
            st.dataframe(
                [
                    {
                        "week": r["start"],
                        "availability": r["availability"],
                        **{
                            k: r["observed"][k]
                            for k in (
                                "status",
                                "events",
                                "eligible_decks",
                                "decklist_coverage",
                                "structural_coverage",
                            )
                        },
                        "excluded": x["reason"],
                    }
                    for r, x in zip(
                        series, [x for x in read(path / "features.json") if x["set_code"] == code]
                    )
                ],
                hide_index=True,
            )

        st.caption(
            "Lower MAE measures closeness to observed levels. Direction measures agreement on rise, fall or stability. A flat forecast may minimize error while missing changes. Its alphabetical tie ranking has no growth interpretation."
        )
    with monitor_tab:
        _monitor(path, real, names, catalog)


def _monitor(
    path: Path, real: bool = False, names: dict | None = None, catalog: Catalog | None = None
) -> None:
    from tcg_intelligence.ml.anomaly_artifacts import load_monitor

    try:
        if real:
            from tcg_intelligence.ml.artifacts import read

            manifest = report = read(path / "monitoring.json")
            rows = read(path / "anomalies.json")
        else:
            manifest, rows, report = load_monitor(path)
    except (OSError, ValueError, KeyError):
        st.warning(
            "Monitoring artifacts unavailable or stale. Run the offline anomaly build in docs/dashboard.md."
        )
        return
    st.subheader("Anomaly overview")
    st.caption(
        ("Historical real observations" if real else "Synthetic set-week signals")
        + " / Higher scores indicate more unusual observations. Scores are not probabilities and have different scales across methods."
    )
    a, b = st.columns(2)
    weeks = manifest["weeks"]
    flagged = [
        r for r in rows if any(v["status"] == "adoption anomaly" for v in r["methods"].values())
    ]
    initial = flagged[-1]["week"] if flagged else weeks[-1]
    week = a.selectbox(
        "Observation week (UTC)",
        weeks,
        index=weeks.index(initial if real else "2026-03-02"),
        key=f"week-{real}",
    )
    method = b.radio("Detection method", manifest["methods"], horizontal=True)
    scoped = [r for r in rows if r["week"] == week]

    def outcome(r: dict) -> str:
        return r["methods"][method]["status"]

    eligible = sum(outcome(r) in ("normal", "adoption anomaly") for r in scoped)
    excluded = sum(
        outcome(r) in ("missing observation", "insufficient current coverage") for r in scoped
    )
    unavailable = sum(outcome(r) in ("not yet available", "unknown availability") for r in scoped)
    alerts = sum(outcome(r) == "adoption anomaly" for r in scoped)
    for col, (label, count) in zip(
        st.columns(5),
        [
            ("Monitored", eligible),
            ("Signals", alerts),
            ("Insufficient evidence", len(scoped) - eligible - excluded - unavailable),
            ("Coverage exclusions", excluded),
            ("Unavailable", unavailable),
        ],
        strict=True,
    ):
        col.metric(label, count)
    st.caption(
        "Watchlist / Rates are fractions. Sort within a method. Coverage warnings do not count as signals."
    )
    st.dataframe(
        pd.DataFrame(
            [
                {
                    "Set": r["set_code"],
                    "Status": outcome(r),
                    "Score": r["methods"][method]["score"],
                    **{LABELS[m]: r["metrics"][m]["current"] for m in manifest["metrics"]},
                    "Decks": r["coverage"]["eligible_decks"],
                }
                for r in scoped
            ]
        ).sort_values("Score", ascending=False),
        height=244,
        hide_index=True,
    )
    codes = [r["set_code"] for r in scoped]
    names = names or {}
    initial = next(
        (r["set_code"] for r in scoped if outcome(r) == "adoption anomaly"),
        next((c for c in codes if c in names), codes[0]),
    )
    code = st.selectbox(
        "Monitored expansion set",
        codes,
        index=codes.index(initial if real else "F07"),
        key=f"monitor-{real}-{week}-{method}",
        format_func=lambda c: f"{c} | {names[c]}" if c in names else c,
    )
    row = next(r for r in scoped if r["set_code"] == code)
    q = row["coverage"]
    st.caption(
        f"{week} / {q['status']} coverage / {q['events']} events / {q['eligible_decks']} eligible decks / {_percent(q['decklist_coverage'])} lists / {_percent(q['structural_coverage'])} structural eligibility / {row['availability']}"
    )
    st.dataframe(
        [
            {
                "Method": name,
                "Status": result["status"],
                "Score": result["score"],
                "Threshold": result["threshold"],
                "Prior weeks": result.get("train_weeks"),
                "Training rows": result.get("train_rows"),
            }
            for name, result in row["methods"].items()
        ],
        hide_index=True,
    )
    st.caption(
        "Median / MAD shows the largest absolute modified z-score. Movement floors are 5 pp for penetration and concentration and 1 pp for share. Forest scores use weekly changes. KPI deviations provide context only."
    )
    series = [r for r in rows if r["set_code"] == code and r["week"] <= week]
    trend = pd.DataFrame(
        [
            {
                "Week": r["week"],
                **{LABELS[m]: r["metrics"][m]["current"] for m in manifest["metrics"]},
            }
            for r in series
        ]
    )
    fig = px.line(
        trend,
        x="Week",
        y=[LABELS[m] for m in manifest["metrics"]],
        markers=True,
        color_discrete_sequence=[TEAL, BLUE, "#AD6625"],
    )
    fig.update_traces(connectgaps=False)
    for r in series:
        if r["gate"] == "insufficient current coverage":
            fig.add_scatter(
                x=[r["week"]] * 3,
                y=[r["metrics"][m]["current"] for m in manifest["metrics"]],
                mode="markers",
                marker={"symbol": "x", "size": 12, "color": "#86642A"},
                showlegend=False,
                name="Insufficient coverage",
            )
        if outcome(r) == "adoption anomaly":
            fig.add_scatter(
                x=[r["week"]] * 3,
                y=[r["metrics"][m]["current"] for m in manifest["metrics"]],
                mode="markers",
                marker={"symbol": "diamond-open", "size": 14, "color": "#BE3347"},
                showlegend=False,
                name="Set signal",
            )
    fig.update_layout(
        height=340,
        legend_title=catalog.label(code) if catalog else code,
        yaxis_title=None,
        legend_orientation="h",
        legend_y=1.16,
    )
    fig.update_xaxes(tickmode="array", tickvals=[r["week"] for r in series], tickformat="%b %d")
    st.plotly_chart(fig.update_yaxes(tickformat=".1%"))
    st.caption(
        "Crosses mark insufficient coverage. Red diamonds mark set-level signals under the selected method. The table shows signed changes and deviations from prior medians."
    )
    st.dataframe(
        [
            {
                "KPI": LABELS[m],
                "Current": v["current"],
                "Previous": v["previous"],
                "Change pp": v["change_pp"],
                "Median": v["median"],
                "MAD": v["mad"],
                "N": v["n"],
                "Deviation pp": v["deviation_pp"],
                "Signed z": v["z"],
                "MAD status": v["status"],
            }
            for m, v in row["metrics"].items()
        ],
        hide_index=True,
    )
    if row.get("growth") and outcome(row) == "adoption anomaly":
        st.markdown("#### Usage-share contributors")
        periods = row["growth"]["periods"]
        st.caption(
            " / ".join(f"{r['week']} with {r['denominator']:,} attributed copies" for r in periods)
        )
        _growth_chart(code, row["growth"], catalog)
    if real:
        st.subheader("Historical monitoring coverage")
        st.caption(
            f"Both methods flagged {report['agreement']} common set-weeks. There are no ground-truth labels. Signals do not establish commercial events."
        )
        st.dataframe(
            [
                {
                    "Scope": scope,
                    "Method": m,
                    **{k: v[k] for k in ("eligible", "alerts", "frequency")},
                }
                for scope in ("primary", "paired")
                for m, v in report[scope].items()
            ],
            hide_index=True,
        )
        return
    st.subheader("Anomaly evaluation")
    st.caption(
        "Exact-week matches to four controlled events. Unannotated alerts have unknown truth. Precision and F1 are unavailable. Agreement does not confirm a real event."
    )
    for scope, title in (("primary", "All assessable rows"), ("paired", "Common set-weeks")):
        st.markdown("**" + title + "**")
        st.dataframe(
            [
                {
                    "Method": m,
                    **{
                        k: v[k]
                        for k in (
                            "weeks",
                            "eligible",
                            "assessable",
                            "hits",
                            "misses",
                            "recall",
                            "alerts",
                            "unannotated_alerts",
                        )
                    },
                }
                for m, v in report[scope].items()
            ],
            hide_index=True,
        )
    st.dataframe(
        [{"Method": m, **event} for m, v in report["primary"].items() for event in v["events"]],
        hide_index=True,
    )
    with st.expander("Weekly alerts, exclusions and sensitivity checks"):
        st.dataframe(report["primary"][method]["weekly"], hide_index=True)
        st.write(report["primary"][method]["statuses"])
        st.caption(
            "Separate final-week feature perturbations. These are hypothetical shifts, outside the published cohort."
        )
        st.json(report["stress"])
    st.caption(
        "A short history makes MAD sensitive to small spreads. The forest uses an in-sample historical threshold and may miss isolated shifts. No method is statistically calibrated."
    )


def render() -> None:
    st.set_page_config(page_title="TCG Intelligence", layout="wide")
    st.sidebar.title("TCG Intelligence")
    page = st.sidebar.radio(
        "Workspace",
        ["Set Intelligence", "Card Intelligence", "Predictive Intelligence", "AI Analyst"],
    )
    cards = page.startswith("Card")
    st.title(page)
    settings = Settings()
    real = False
    names, dates_by_set, card_names = {}, {}, {}
    window_start, window_end = START, END
    identity = None
    if settings.data_use_policy == RESEARCH:
        if st.get_option("server.address") not in ("127.0.0.1", "localhost"):
            st.error("Private research requires a loopback-only server.")
            return
        mode = st.sidebar.radio(
            "Dataset", ["Real Data — Portfolio v1", "Synthetic Demo — fiction-2"], key="mode"
        )
        real = mode.startswith("Real")
    if page == "AI Analyst":
        if settings.data_use_policy != "synthetic":
            st.warning("AI Analyst requires the synthetic policy. Restart in Synthetic Demo mode.")
            return
        from tcg_intelligence.analyst import render_analyst

        if (
            st.radio("Mode", ["Data Analysis", "Knowledge Assistant"], horizontal=True)
            == "Knowledge Assistant"
        ):
            from tcg_intelligence.knowledge_ui import render_knowledge

            render_knowledge(settings.data_use_policy)
        else:
            render_analyst(settings, _growth_chart, TEAL)
        return
    if real:
        try:
            identity = private.source_info(settings)
            catalog = Catalog.portfolio(settings.data_use_policy, paths(settings)[1] / "catalog-v2")
            names, dates_by_set, card_names = (
                catalog.sets,
                catalog.dates,
                {(s, n): v for (_, s, n), v in catalog.cards.items()},
            )
        except (ValueError, OSError, KeyError):
            st.error("Verified Portfolio v1 research evidence unavailable.")
            return
        run = identity["acquisition_id"]
        st.caption(
            f"Catalog v2 | {len(names)}/22 set names | {len(dates_by_set)}/22 release dates | {len(card_names)}/825 printing names"
        )
        window_start, window_end = REAL_START, REAL_END
        st.info(
            "Private research | Limitless Play | Portfolio v1 | Online Standard | Unique Top-64 placements | English metadata from TCGdex where verified"
        )
        st.caption(
            "Sampled competitive deck adoption only. No inference about sales, demand, ownership, market share, sealed purchases or global adoption. Set codes do not identify individual product SKUs."
        )
    else:
        st.info(
            "Synthetic demonstration · Fictional Standard online decks · Gameplay legality unverified"
        )
        if page == "Predictive Intelligence":
            predictive()
            return
        run = (
            RUN2
            if settings.data_use_policy == RESEARCH
            else st.sidebar.selectbox("Cohort", [RUN2, RUN])
        )
        dates_by_set = RELEASES
    v2 = run == RUN2
    if page == "Predictive Intelligence":
        dates = (window_start, window_end - timedelta(days=1))
    else:
        dates = st.sidebar.date_input(
            "UTC dates (inclusive)",
            (window_start, window_end - timedelta(days=1)),
            min_value=window_start,
            max_value=window_end - timedelta(days=1),
            key=f"dates-{run}",
        )
    if len(dates) != 2:
        st.info("Choose an end date.")
        return
    period = (
        "week"
        if page == "Predictive Intelligence"
        else st.sidebar.radio("Trend interval", ["week", "month"], horizontal=True)
    )
    top = 10 if page == "Predictive Intelligence" else st.sidebar.slider("Top N", 1, 30, 10)
    start, last = dates
    end = last + timedelta(days=1)
    try:
        total = (
            private_fetch(identity, "total", start, end) if real else fetch("total", start, end, v2)
        )
    except (OSError, ValueError, RuntimeError, PyMongoError, KeyError):
        st.error(
            "Cannot verify this cohort. Check local Docker and the selected dataset in docs/dashboard.md."
        )
        st.stop()
    p = total["periods"][0]
    p["release_dates"] = dates_by_set
    q = quality(p)
    sample = p["sample"]
    st.caption(f"{run}  /  {start} through {last} UTC  /  {q['status']} coverage")
    for col, (label, value) in zip(
        st.columns(5),
        [
            ("Tournaments", q["events"]),
            ("Eligible decks", q["eligible_decks"]),
            ("Decklists", _percent(q["decklist_coverage"])),
            ("Eligible of available", _percent(q["structural_coverage"])),
            ("Observed sets", len(entities(total))),
        ],
    ):
        col.metric(label, value)
    st.caption(
        f"{q['available']} available of {q['standings']} retained standings · {sample['printing_assessable_decks']} printing-assessable decks · {q['set_assessable_decks']} set-assessable decks · {q['known_set_copies']:,} attributed copies · Completion unknown for {sample['completion_status'].get('unknown', 0)} tournaments"
    )
    if page == "Predictive Intelligence":
        predictive(identity, names, catalog)
        return
    snapshot = (
        private_fetch(identity, period, start, end) if real else fetch(period, start, end, v2)
    )
    snapshot["release_dates"] = dates_by_set
    for part in snapshot["periods"]:
        part["release_dates"] = dates_by_set

    if not real:
        catalog = (
            Catalog.fiction(set(entities(total, True))) if v2 else Catalog({}, {}, {}, "fiction-1")
        )

    def display(key: tuple) -> str:
        return catalog.label(*key)

    with st.expander("Period coverage and evidence", expanded=q["status"] != "sufficient"):
        st.caption(
            "End dates are exclusive. Boundary periods may be partial. Gaps indicate missing or undefined results."
        )
        st.dataframe(
            [
                dict(start=r["start"], end=r["end_exclusive"], **quality(r))
                for r in snapshot["periods"]
            ]
        )
        st.write(total["batch_id"], sample["completion_status"])
    st.sidebar.subheader("Display filters")
    st.sidebar.caption("These filters preserve cohort denominators.")
    code = st.sidebar.selectbox(
        "Set code",
        [None] + [s for s, _ in entities(total)],
        key=f"sets-{run}",
        format_func=lambda x: display((x, None)) if x else "All sets",
    )
    number = (
        st.sidebar.text_input("Collector number", key=f"number-{run}").strip() if cards else None
    )
    keys = entities(total, cards, code, number)
    if cards and catalog.cards:
        names_available = sorted(
            {catalog.cards.get(("PTCG", s, n)) for s, n in keys} - {None, ""}, key=normalized
        )
        selected = st.sidebar.selectbox(
            "Card name",
            names_available,
            index=None,
            placeholder="Search observed card names",
            key=f"name-{run}-{code}-{number}",
        )
        if selected:
            match = catalog.resolve(selected, code, number or None, "clarify")
            keys = [k for k in keys if ("PTCG", *k) in match.identities]
            if len(keys) > 1:
                choice = st.sidebar.selectbox(
                    "Choose a printing",
                    keys,
                    index=None,
                    format_func=display,
                    key=f"printing-{run}-{selected}-{code}",
                )
                if not choice:
                    st.info("Several observed printings share this name. Select one printing.")
                    return
                keys = [choice]
    if not keys:
        st.warning("No observed results for this selection.")
        return
    table = pd.DataFrame([{"Identity": display(k), **_row(p, k)} for k in keys])
    metrics = list(table.columns[1:])
    for col, m, color in zip(st.columns(1 if cards else 2), metrics, [TEAL, BLUE]):
        ranked = table.nlargest(top, m).dropna(subset=[m])
        fig = px.bar(
            ranked,
            x=m,
            y="Identity",
            orientation="h",
            color_discrete_sequence=[color],
            text_auto=".1%",
        )
        fig.update_layout(
            title=m + " ranking",
            height=max(320, 32 * len(ranked) + 100),
            yaxis_title=None,
            xaxis_title=None,
            margin={"t": 55, "b": 20},
        )
        col.plotly_chart(fig.update_yaxes(autorange="reversed").update_xaxes(tickformat=".0%"))
    key = st.selectbox(
        "Source printing" if cards else "Expansion set",
        sorted(keys, key=lambda k: (k not in card_names if cards else k[0] not in names, k)),
        format_func=display,
        key=f"detail-{run}-{cards}-{code}-{number}",
    )
    detail = _row(p, key)
    if real:
        st.caption(
            f"{display(key)} | Release date {dates_by_set.get(key[0]) or 'No single verified date'}"
        )
    for col, (m, v) in zip(st.columns(3), detail.items()):
        col.metric(
            m,
            (
                _percent(v)
                if m not in ("Copies", "Mean copies when included")
                else (f"{v:,}" if m == "Copies" else f"{v:,.2f}")
                if v is not None
                else "—"
            ),
        )
    if not cards:
        st.caption(
            f"Concentration denominator · {sum(v for (c, _), v in p['counts'].assessable_printing_copies.items() if c == key[0]):,} printing-attributed copies in this set"
        )
    trend = pd.DataFrame([{"UTC": r["start"], **_row(r, key)} for r in snapshot["periods"]])
    fig = px.line(
        trend,
        x="UTC",
        y=metrics[:1] if cards else metrics,
        markers=True,
        color_discrete_sequence=[TEAL, BLUE, "#B45E24"],
    )
    fig.update_traces(connectgaps=False)
    st.plotly_chart(
        fig.update_layout(
            legend_title=display(key), yaxis_title=None, legend_orientation="h", legend_y=1.12
        ).update_yaxes(tickformat=".2%" if cards else ".0%")
    )
    if not cards:
        _growth(snapshot, key[0], catalog)
    st.subheader("Source printings" if cards else "Set comparison")
    search = st.text_input("Search identity", key=f"search-{run}-{cards}")
    shown = table[table.Identity.str.contains(search, case=False, regex=False)].sort_values(
        metrics[0], ascending=False
    )
    st.caption("Rates are fractions in the table. Click a heading to sort.")
    st.dataframe(shown, hide_index=True)
    if real:
        return
    st.download_button(
        "Export filtered aggregates",
        json.dumps(
            {
                "origin": "synthetic",
                "batch": total["batch_id"],
                "filters": total["filters"],
                "coverage": q,
                "rows": json.loads(shown.to_json(orient="records")),
            },
            indent=2,
        ),
        "synthetic-adoption.json",
        "application/json",
    )


if __name__ == "__main__":
    render()
