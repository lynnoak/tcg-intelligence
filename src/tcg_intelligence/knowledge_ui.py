"""Knowledge mode for AI Analyst."""

from time import perf_counter

import streamlit as st

from .analyst import _BUSY
from .knowledge import encoder, inspect, retrieve
from .knowledge_answer import respond

EXAMPLES = [
    "What is the difference between set penetration rate and usage share?",
    "How is card inclusion rate calculated?",
    "What does a Median / MAD anomaly score represent?",
    "What is the current retail price of a Charizard card?",
]


def render_knowledge(policy: str) -> None:
    if policy != "synthetic":
        st.warning("Synthetic policy required.")
        return
    try:
        index = inspect()
    except Exception:  # noqa: BLE001 - contain third-party failures at the UI boundary
        st.warning(
            "Knowledge index missing, stale or unreadable. Run uv run --offline python scripts/knowledge.py build"
        )
        return
    m = index[0]
    st.caption(
        f"Ready · {len(m['sources'])} documents · {len(m['rows'])} passages · index v{m['version']} · corpus built {m['built']} · {m['model']} {m['revision'][:8]}"
    )
    example = st.selectbox("Example question", EXAMPLES)
    with st.form("knowledge"):
        q = st.text_area(
            "Knowledge question", example, key="query_" + example, max_chars=400
        ).strip()
        submit = st.form_submit_button("Ask")
    key = (m["built"], q)
    state = st.session_state
    if submit and q and state.get("knowledge_key") != key:
        if not _BUSY.acquire(blocking=False):
            st.warning("Another request is running.")
            return
        try:
            with st.spinner("Searching local documentation…"):
                start = perf_counter()
                hits = retrieve(index, encoder(), q)
                elapsed = perf_counter() - start
                result = respond(q, hits)
                state.knowledge_result = dict(result, retrieval_seconds=elapsed)
                state.knowledge_key = key
        except Exception:  # noqa: BLE001 - contain third-party failures at the UI boundary
            st.error("Retrieval unavailable. Check cached MiniLM, RAM and question length.")
            return
        finally:
            _BUSY.release()
    if st.button("Clear result"):
        state.pop("knowledge_key", None)
        state.pop("knowledge_result", None)
    if state.get("knowledge_key") != key:
        return
    result = state.knowledge_result
    st.info(result["status"])
    if "answer" in result:
        st.text(result["answer"])
    for r in result["evidence"]:
        label = "Cited" if r["id"] in result.get("citations", []) else "Retrieved"
        with st.expander(f"{label} · {r['section']} · {r['id']}"):
            st.caption(
                f"{r['path']} lines {r['start']}–{r['end']} · rank {r['rank']} · cosine {r['score']:.3f}"
            )
            st.text(r["text"])
    with st.expander("Diagnostics"):
        st.json({k: v for k, v in result.items() if k not in ("evidence", "answer")})
