"""Single-question Streamlit workspace for the supervised fiction-2 workflow."""

import os
from collections.abc import Callable
from subprocess import SubprocessError
from threading import Lock

import httpx
import ollama
import plotly.express as px
import streamlit as st
from pymongo.errors import PyMongoError

from .config import Settings
from .entities import fictional
from .llm.analytics import Analytics, demo
from .llm.ollama_client import HOST, resources
from .llm.workflow import DEFAULT, ask, configure
from .storage.business_target import open_business_database

EXAMPLES = {
    "Expansion adoption": "What was the penetration rate of F07 during the week of March 2, 2026?",
    "Named printing": "How many copies of Fable F07 7 were played during the week of March 2, 2026?",
    "Exact printing": "How many copies of F07 printing 007 were played during the week of March 2, 2026?",
    "Top printings": "Rank the top three F07 card printings by total copies during the latest available week.",
    "Weekly trend": "Show the weekly penetration rate of F07 for all five weeks starting in March 2026.",
    "Growth contributions": "Which five card printings contributed most to the change in F07 usage share between the weeks of March 2 and March 9, 2026?",
    "Frozen forecast": "Retrieve the frozen usage share forecast for F02 for target week 2026-04-06.",
    "Historical anomaly": "Check F06 for anomalies in week 2026-03-09 using Median / MAD with penetration rate as context.",
}
_BUSY = Lock()


def availability() -> str:
    """List installed tags on loopback without requesting inference."""
    try:
        response = httpx.get(HOST + "/api/tags", timeout=2, trust_env=False)
        response.raise_for_status()
        if any(m["name"] == DEFAULT for m in response.json()["models"]):
            return "Installed"
        return "Model missing"
    except (httpx.HTTPError, ValueError, TypeError, KeyError):
        return "Ollama unavailable"


def execute(settings: Settings, question: str, interpret: bool) -> dict:
    if settings.data_use_policy != "synthetic":
        return {"problem": "AI Analyst requires the synthetic policy."}
    if not _BUSY.acquire(blocking=False):
        return {"problem": "Another analysis is running. Please wait."}
    try:
        for key in (
            "LANGSMITH_TRACING",
            "LANGCHAIN_TRACING",
            "LANGCHAIN_TRACING_V2",
            "LANGSMITH_TRACING_V2",
        ):
            os.environ[key] = "false"
        provider = configure(DEFAULT, "V4", "langchain")
        client = provider.native.client
        _, batch = demo.evidence(demo.directory(v2=True), v2=True)
        with open_business_database(settings) as db:
            session = Analytics(db, batch)
            state = resources(client)
            if state["loaded"] or state["ram_mib"] < 2048 or state["vram_mib"] < 5400:
                return {
                    "problem": f"Analysis paused. Need idle Ollama, 2,048 MiB free RAM and 5,400 MiB free VRAM. Free now · {state['ram_mib']:,} MiB RAM · {state['vram_mib']:,} MiB VRAM · {len(state['loaded'])} resident models."
                }
            try:
                record = ask(question, provider, session, schema="V4", interpret=interpret)
            finally:
                try:
                    if any(m.model == DEFAULT for m in client.ps().models):
                        client.generate(model=DEFAULT, keep_alive=0)
                except (httpx.HTTPError, ollama.ResponseError, OSError):
                    st.warning("Could not confirm model unload. Check ollama ps.")
        return {
            **{
                k: record[k]
                for k in (
                    "question",
                    "status",
                    "outcome",
                    "repair",
                    "calls",
                    "seconds",
                    "constraints",
                    "normalized",
                    "comparison",
                    "resolution",
                    "choices",
                    "executions",
                    "presentation",
                    "interpretation",
                    "final",
                )
                if k in record and (k != "final" or record["status"] == "clarify")
            },
            "attempts": [
                {"status": a["status"], "filters": a.get("normalized")} for a in record["attempts"]
            ],
        }
    except (httpx.HTTPError, ollama.ResponseError, ConnectionError):
        return {"problem": "Local Ollama did not respond. Check the service and retry."}
    except (
        ValueError,
        KeyError,
        RuntimeError,
        MemoryError,
        OSError,
        PyMongoError,
        SubprocessError,
    ):
        return {
            "problem": "Cannot verify local resources, model digest or synthetic evidence. Check Docker, GPU and fiction-2 setup."
        }
    finally:
        _BUSY.release()


def _value(value: float | None, unit: str = "") -> str:
    if value is None:
        return "Unavailable"
    return f"{value:.2%}" if unit == "proportion" else f"{value:,.4f}".rstrip("0").rstrip(".")


def _identity(row: dict) -> str:
    if row["collector_number"]:
        return f"{row['set_code']} / {row['collector_number']} | {fictional(row['set_code'], row['collector_number'])}"
    return row["set_code"]


def _evidence(view: dict, growth_chart: Callable, color: str) -> None:
    facts, filters, details = view["facts"], view["filters"], view["details"]
    mode = filters.get("mode")
    unit = view["unit"]
    st.subheader(view["title"])
    st.caption(f"{view['metric_id']} · {view['definition']} · {view['unit_label']}")
    if view["status"] in ("partial", "unavailable") or any(r["value"] is None for r in facts):
        st.warning("Some or all observations are unavailable. Missing values are shown as gaps.")
    if not facts:
        st.info("No observations returned.")
        return
    row = facts[0]
    st.caption(f"{row['start']} to {facts[-1]['end_exclusive']} exclusive · UTC")
    if mode == "ranking":
        population = "printings" if "collector_number" in filters else "sets"
        st.write(
            f"Top {filters['top']} · All recorded {population} · {filters['set_code'] or 'All sets'}"
        )
        fig = px.bar(
            x=[r["value"] for r in facts],
            y=[_identity(r) for r in facts],
            orientation="h",
            color_discrete_sequence=[color],
        )
        fig.update_yaxes(autorange="reversed", title=None)
        fig.update_xaxes(
            title=view["unit_label"], tickformat=".1%" if unit == "proportion" else None
        )
        st.plotly_chart(fig.update_layout(height=max(280, 36 * len(facts) + 100)))
    elif mode == "time_series":
        st.write(
            f"{_identity(row)} · {len(facts)} of {len(view['coverage'])} validated {filters['period']} periods returned"
        )
        fig = px.line(
            x=[r["start"] for r in facts],
            y=[r["value"] for r in facts],
            markers=True,
            color_discrete_sequence=[color],
        )
        fig.update_traces(connectgaps=False)
        fig.update_yaxes(
            title=view["unit_label"], tickformat=".1%" if unit == "proportion" else None
        )
        st.plotly_chart(
            fig.update_xaxes(
                title="Period start · UTC", tickvals=[r["start"] for r in facts], tickformat="%b %d"
            )
        )
    elif "growth" in details:
        growth = details["growth"]
        st.write(f"{row['set_code']} · {filters['previous']} vs {filters['current']}")
        if growth["change_pp"] is not None and growth["other_pp"] is not None:
            growth_chart(row["set_code"], growth)
        else:
            st.warning("Contribution breakdown unavailable.")
    else:
        cols = st.columns(3)
        cols[0].metric(
            f"{_identity(row)} · {view['metric'].replace('_', ' ').title()}",
            _value(row["value"], unit),
        )
        if "forecast" in details:
            f = details["forecast"]
            cols[1].metric("Stored method", f["method"])
            cols[2].metric("Final MAE (pp)", _value(f["final_mae_pp"]))
            st.write(
                f"Requested target {filters['target_week']} · Stored target {f['target_week']} · Origin {f['forecast_origin']}"
            )
            st.caption(
                f"{f['family'].title()} · Selected in evaluation {'yes' if f['selected'] else 'no'} · {f['evaluated_rows']} evaluated rows · Uncertainty {f['uncertainty']}"
            )
        elif "anomaly" in details:
            a = details["anomaly"]
            cols[1].metric("Historical median", _value(a["median"], unit))
            cols[2].metric("Anomaly score", _value(a["score"]))
            st.write(
                f"{a['method']} · {a['assessment'].title()} · Threshold {_value(a['threshold'])}"
            )
            st.caption(f"Reference weeks · {', '.join(a['reference_weeks']) or 'Unavailable'}")
        else:
            cols[1].metric("Numerator", _value(row["numerator"]))
            if row["denominator"] is not None:
                cols[2].metric("Denominator", _value(row["denominator"]))
    if mode in ("ranking", "time_series") or "growth" in details:
        st.dataframe(facts, hide_index=True)
    st.caption(view["limitations"])
    if view["coverage"]:
        sample = view["coverage"][0]
        if len(view["coverage"]) == 1:
            st.caption(
                f"{sample['eligible_decks']} eligible decks · {sample['events']} events · {sample['status']} coverage"
            )
    with st.expander("Coverage, provenance and limitations"):
        st.dataframe(view["coverage"], hide_index=True)
        st.json(view["provenance"])
        st.write(view["source_limitations"])
        st.text("\n".join(view["lines"]))


def show(record: dict, growth_chart: Callable, color: str) -> None:
    if "problem" in record:
        st.warning(record["problem"])
        return
    st.divider()
    st.caption("Last submitted question")
    st.text(record["question"])
    stages = record["outcome"]
    if record.get("resolution", {}).get("basis"):
        st.caption(record["resolution"]["basis"])
    if record["status"] == "comparison":
        labels = dict(zip(record["resolution"]["identities"], record["resolution"]["labels"]))

        def comparison_label(item: dict) -> str:
            args = item["normalized"]
            return labels["PTCG", args["set_code"], args["collector_number"]]

        st.subheader("Observed printings compared separately")
        table = []
        for item in record["comparison"]:
            label = comparison_label(item)
            if "error" in item:
                st.warning(f"{label} unavailable. Evidence could not be verified.")
                continue
            view = item["presentation"]
            table.extend(
                {"Printing": label, "Period": r["start"], "Value": r["value"], "Unit": view["unit"]}
                for r in view["facts"]
            )
        if table:
            st.dataframe(table, hide_index=True)
            st.plotly_chart(px.bar(table, x="Period", y="Value", color="Printing", barmode="group"))
        for item in record["comparison"]:
            if "error" not in item:
                st.subheader(comparison_label(item))
                _evidence(item["presentation"], growth_chart, color)
    elif record["status"] == "clarify":
        if record["repair"] == "failed":
            st.warning("The corrected request failed validation. No tool ran.")
        st.info(record["final"])
        if choices := record.get("choices"):
            selected = st.selectbox(
                "Observed printing",
                list(choices),
                index=None,
                key="candidate-" + record["question"],
            )
            st.button(
                "Use selection",
                disabled=not selected,
                on_click=_select,
                args=(choices.get(selected),),
            )
            st.caption("Use selection updates the question. Press Run Analysis to confirm.")
    elif (
        stages.get("scope") != "verified_explicit_constraints"
        or stages.get("presentation") != "rendered"
        or stages.get("evidence") not in ("complete", "partial", "unavailable")
    ):
        st.error(
            "Analysis stopped without validated evidence. Check local memory, service and execution status."
            if record["status"] == "runtime_error"
            else "Evidence could not be verified for this question. No answer is displayed."
        )
    else:
        _evidence(record["presentation"], growth_chart, color)
        if stages["interpretation"] == "validated":
            st.subheader("AI interpretation")
            st.text(record["interpretation"]["label"])
        elif stages["interpretation"] != "not_requested":
            st.info(
                "AI interpretation was unavailable or failed validation. The analytical evidence is unchanged."
            )
    with st.expander("Request, validation and execution"):
        st.caption(
            f"V4 → V2 · {record['calls']} model calls · {record['seconds']:.2f} s · Repair {record['repair']}"
        )
        st.json(
            {
                "executions": record.get("executions", 0),
                "resolution": record.get("resolution"),
                "requested": record.get("constraints"),
                "executed": record.get("normalized"),
                "validation": stages,
                "attempts": record["attempts"],
            }
        )


def _select(question: str) -> None:
    st.session_state.ai_question = question
    st.session_state.pop("ai_result", None)


def _populate() -> None:
    st.session_state.ai_question = EXAMPLES.get(st.session_state.ai_example, "")


def _reset() -> None:
    st.session_state.pop("ai_result", None)
    st.session_state.update(ai_question="", ai_example=None, ai_interpret=False)


def render_analyst(settings: Settings, growth_chart: Callable, color: str) -> None:
    st.write("Explore competitive deck adoption, frozen forecasts and historical anomalies.")
    st.info(
        f"Synthetic Demo · fiction-2 · {demo.START} to {demo.END} exclusive UTC · Reference {demo.END}"
    )
    status = availability()
    st.caption(f"Local Ollama · {DEFAULT} · {status} · LangChain · V4 → V2")
    if status != "Installed":
        st.warning("Check the local Ollama service and installed model, then refresh.")
    st.selectbox(
        "Example question",
        list(EXAMPLES),
        index=None,
        key="ai_example",
        on_change=_populate,
        placeholder="Choose an analysis or write your own",
    )
    question = st.text_area(
        "Business question",
        key="ai_question",
        placeholder="Specify a metric, set or printing, and period.",
        max_chars=600,
    )
    interpret = st.toggle("Add validated AI interpretation", key="ai_interpret")
    run, clear = st.columns([1, 3])
    submitted = run.button(
        "Run Analysis", type="primary", disabled=not question.strip() or status != "Installed"
    )
    clear.button("Reset", on_click=_reset)
    st.caption(
        "Use fictional data only. Competitive adoption does not measure sales, inventory demand or ownership."
    )
    if submitted and (
        st.session_state.get("ai_last") != (question.strip(), interpret)
        or "ai_result" not in st.session_state
        or "problem" in st.session_state.ai_result
    ):
        st.session_state.ai_last = (question.strip(), interpret)
        with st.spinner("Checking resources and validating local analytical evidence…"):
            st.session_state.ai_result = execute(settings, question.strip(), interpret)
    if "ai_result" in st.session_state:
        show(st.session_state.ai_result, growth_chart, color)
