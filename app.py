import json
from datetime import datetime

import pandas as pd
import streamlit as st

from backend.dashboard.repository import (
    get_dashboard_metrics,
    list_recent_analyses,
    get_analysis,
    save_analysis_result,
    list_approval_history,
    list_validation_history,
)
from backend.validation.repository import list_recommendations
from backend.validation.approval import (
    approve_recommendation,
    reject_recommendation,
)
from backend.validation.validation_service import validate_recommendation
from backend.db.statistics import discover_slow_queries


st.set_page_config(
    page_title="Autonomous DB Performance Analyst",
    page_icon="📊",
    layout="wide",
)

st.title("Autonomous Database Performance Analyst")
st.caption("Evidence-driven PostgreSQL query analysis, human-reviewed recommendations, and isolated validation.")

PAGES = [
    "Overview",
    "Analyze Query",
    "Recommendations",
    "History",
]
page = st.sidebar.radio("Navigation", PAGES)
st.sidebar.divider()
st.sidebar.caption("Analysis uses read-only EXPLAIN. Index validation runs only against the configured test database and rolls back its changes.")


def safe_dataframe(rows):
    if not rows:
        return pd.DataFrame()
    normalized = []
    for row in rows:
        normalized.append({
            key: (
                json.dumps(value, default=str, ensure_ascii=False)
                if isinstance(value, (dict, list))
                else value
            )
            for key, value in dict(row).items()
        })
    return pd.DataFrame(normalized)


def show_metric(label, value, help_text=None):
    st.metric(label, value, help=help_text)


def render_overview():
    st.subheader("System overview")
    try:
        metrics = get_dashboard_metrics()
    except Exception as exc:
        st.error(f"Could not load dashboard metrics: {type(exc).__name__}: {exc}")
        st.info("Check APP_DB_* settings and apply database/setup/09_dashboard_history.sql.")
        return

    cols = st.columns(4)
    with cols[0]:
        show_metric("Analyses", metrics["analyses"])
    with cols[1]:
        show_metric("Recommendations", metrics["recommendations"])
    with cols[2]:
        show_metric("Pending review", metrics["pending"])
    with cols[3]:
        show_metric("Successful validations", metrics["successful_validations"])

    cols = st.columns(4)
    with cols[0]:
        show_metric("Approved for test", metrics["approved"])
    with cols[1]:
        show_metric("Rejected", metrics["rejected"])
    with cols[2]:
        show_metric("Improved", metrics["improved"])
    with cols[3]:
        show_metric("Average improvement", f'{metrics["average_improvement"]:.2f}%')

    st.divider()
    left, right = st.columns([1.15, 1])
    with left:
        st.markdown("#### Recent query analyses")
        try:
            analyses = list_recent_analyses(limit=8)
            if analyses:
                st.dataframe(safe_dataframe(analyses), use_container_width=True, hide_index=True)
            else:
                st.info("No analyses have been saved yet. Run a query analysis to populate this section.")
        except Exception as exc:
            st.warning(f"Analysis history unavailable: {exc}")
    with right:
        st.markdown("#### Top expensive queries")
        try:
            target_engine = st.session_state.get("target_engine")

            if target_engine is None:

                st.info(
                    "Connect a target PostgreSQL database to "
                    "discover its expensive queries."
                )

            else:
                try:
                    slow = discover_slow_queries(
                        target_engine=target_engine,
                        limit=8,
                        sort_by="total_time"
                    )

                    if slow:
                        display = [{
                            "Calls": item.get("calls"),
                            "Total time (ms)": round(
                                float(item.get("total_exec_time") or 0), 2
                            ),
                            "Mean time (ms)": round(
                                float(item.get("mean_exec_time") or 0), 2
                            ),
                            "Query": item.get("query"),
                        } for item in slow]

                        st.dataframe(
                            pd.DataFrame(display),
                            use_container_width=True,
                            hide_index=True
                        )

                    else:
                        st.info("No query statistics found.")

                except Exception as exc:
                    st.warning(
                        f"Slow-query statistics unavailable: "
                        f"{type(exc).__name__}: {exc}"
                    )
        except Exception as exc:
            st.warning(f"Slow-query statistics unavailable: {type(exc).__name__}: {exc}")


def render_analysis():
    st.subheader("Analyze a PostgreSQL query")
    st.info("The analysis captures EXPLAIN (FORMAT JSON) in a read-only transaction. It does not execute the SELECT or modify database objects.")
    sql_query = st.text_area(
        "SQL SELECT query",
        height=150,
        placeholder="SELECT * FROM film WHERE rental_duration = 7;",
        key="sql_query_input",
    )
    if st.button(
        "Run performance analysis",
        type="primary",
        disabled=not sql_query.strip()
    ):

        target_engine = st.session_state.get("target_engine")

        if target_engine is None:

            st.error(
                "No target database is connected. "
                "Please connect a PostgreSQL database first."
            )

        else:

            try:
                with st.spinner(
                    "Running LangGraph workflow: "
                    "plan → diagnostics → documentation retrieval "
                    "→ Gemini analysis → recommendations..."
                ):

                    from backend.agent.graph import analyze_query

                    result = analyze_query(
                        sql_query,
                        target_engine
                    )

                st.session_state["latest_analysis"] = result

                try:
                    save_analysis_result(result)

                    st.success(
                        "Analysis completed and saved to history."
                    )

                except Exception as persist_exc:

                    st.warning(
                        "Analysis completed, but history persistence "
                        f"failed: {type(persist_exc).__name__}: "
                        f"{persist_exc}"
                    )

            except Exception as exc:

                st.error(
                    f"Analysis failed: {type(exc).__name__}: {exc}"
                )

    result = st.session_state.get("latest_analysis")
    if not result:
        st.caption("Your latest analysis will appear here.")
        return

    st.divider()
    st.markdown("### Query Performance Analysis")
    st.markdown(result.get("analysis", "No LLM analysis text was returned."))

    plan = result.get("plan_analysis", {})
    observations = plan.get("observations", {})
    st.markdown("### Execution plan summary")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Plan nodes", observations.get("node_count", 0))
    c2.metric("Scan nodes", len(observations.get("scan_nodes", [])))
    c3.metric("Join nodes", len(observations.get("join_nodes", [])))
    c4.metric("Sort nodes", len(observations.get("sort_nodes", [])))

    with st.expander("Plan nodes", expanded=False):
        st.dataframe(safe_dataframe(plan.get("nodes", [])), use_container_width=True, hide_index=True)
    with st.expander("Raw PostgreSQL plan JSON", expanded=False):
        st.json(plan.get("raw_plan", {}))
    with st.expander("Deterministic diagnostic findings", expanded=True):
        findings = result.get("diagnostic_findings", [])
        if findings:
            for idx, finding in enumerate(findings, start=1):
                severity = str(finding.get("severity", "unknown")).upper()
                st.markdown(f"**{idx}. {finding.get('title', 'Finding')}** · `{severity}` · `{finding.get('rule_id', 'UNKNOWN')}`")
                st.write(finding.get("message", ""))
                if finding.get("recommendation"):
                    st.caption(f"Recommendation: {finding['recommendation']}")
                if finding.get("evidence"):
                    st.json(finding["evidence"])
                st.divider()
        else:
            st.success("No configured deterministic diagnostic rule identified an issue in this plan.")
    with st.expander("Retrieved PostgreSQL documentation", expanded=False):
        for doc in result.get("retrieved_docs", []):
            st.markdown(f"**{doc.get('title', 'Documentation')}** · similarity {doc.get('similarity', 'N/A')}")
            st.caption(doc.get("source", ""))
            st.write(doc.get("text", ""))
            st.divider()
    with st.expander("Recommendation candidates created", expanded=True):
        candidates = result.get("recommendation_candidates", [])
        if candidates:
            st.dataframe(safe_dataframe(candidates), use_container_width=True, hide_index=True)
        else:
            st.info("No recommendation candidates were generated for this analysis.")
    st.caption(f"Analysis ID: {result.get('analysis_id', 'not available')}")


def render_recommendations():
    st.subheader("Recommendation management")
    status_filter = st.selectbox(
        "Filter by status",
        ["ALL", "PENDING_REVIEW", "APPROVED_FOR_TEST", "REJECTED"],
        index=0,
    )
    try:
        items = list_recommendations(
            status=None if status_filter == "ALL" else status_filter,
            limit=200,
        )
    except Exception as exc:
        st.error(f"Could not load recommendations: {type(exc).__name__}: {exc}")
        return

    if not items:
        st.info("No recommendations match this filter.")
        return

    st.dataframe(safe_dataframe(items), use_container_width=True, hide_index=True)
    labels = {
        f"{item['candidate_id']} | {item.get('title', 'Untitled')} | {item.get('status', '')}": item
        for item in items
    }
    selected_label = st.selectbox("Inspect a recommendation", list(labels.keys()))
    item = labels[selected_label]

    st.markdown("#### Recommendation details")
    st.write(f"**Title:** {item.get('title')}")
    st.write(f"**Rule:** `{item.get('source_rule')}`")
    st.write(f"**Action:** `{item.get('action_type')}`")
    st.write(f"**Relation:** {item.get('relation')}")
    st.write(f"**Description:** {item.get('description')}")
    st.write(f"**Original SQL:**")
    st.code(item.get("sql_query", ""), language="sql")
    checks = item.get("required_checks", [])
    if isinstance(checks, str):
        try:
            checks = json.loads(checks)
        except json.JSONDecodeError:
            checks = [checks]
    st.write("**Required checks:**")
    for check in checks or []:
        st.markdown(f"- {check}")

    candidate_id = item["candidate_id"]
    current_status = item.get("status")

    if current_status == "PENDING_REVIEW":
        st.markdown("#### Human decision")
        with st.form("recommendation_decision_form"):
            reviewer = st.text_input("Reviewer identifier", placeholder="e.g. analyst_01")
            note = st.text_area("Decision note (optional)")
            approve_col, reject_col = st.columns(2)
            approve = approve_col.form_submit_button("Approve for isolated testing", type="primary")
            reject = reject_col.form_submit_button("Reject recommendation")
        if approve or reject:
            if not reviewer.strip():
                st.error("Reviewer identifier is required.")
            else:
                try:
                    decision = (
                        approve_recommendation(candidate_id, reviewer.strip(), note.strip() or None)
                        if approve
                        else reject_recommendation(candidate_id, reviewer.strip(), note.strip() or None)
                    )
                    st.success(f"Decision recorded: {decision['status']}")
                    st.rerun()
                except Exception as exc:
                    st.error(f"Could not record decision: {type(exc).__name__}: {exc}")

    elif current_status == "APPROVED_FOR_TEST":
        st.markdown("#### Controlled validation")
        st.warning("Validation executes the supported SELECT against the isolated test database and creates a temporary index inside a transaction that is rolled back.")
        confirm = st.checkbox("I understand this runs against the configured test database only.")
        if st.button("Run validation benchmark", type="primary", disabled=not confirm):
            try:
                with st.spinner("Benchmarking before and after the temporary index..."):
                    result = validate_recommendation(candidate_id, repetitions=3)
                st.session_state["last_validation"] = result
                if result.get("status") == "COMPLETED":
                    st.success(f"Validation completed: {result.get('verdict')}")
                else:
                    st.error(f"Validation status: {result.get('status')} — {result.get('error', '')}")
                st.json(result)
            except Exception as exc:
                st.error(f"Validation request failed: {type(exc).__name__}: {exc}")
    else:
        st.info(f"This recommendation has already been processed: {current_status}.")


def render_history():
    st.subheader("Analysis and validation history")
    tab_analyses, tab_approvals, tab_validations = st.tabs(
        ["Query analyses", "Approval audit", "Validation results"]
    )
    with tab_analyses:
        try:
            analyses = list_recent_analyses(limit=200)
            if not analyses:
                st.info("No saved query analyses yet.")
            else:
                st.dataframe(safe_dataframe(analyses), use_container_width=True, hide_index=True)
                ids = [str(row["analysis_id"]) for row in analyses]
                selected_id = st.selectbox("Open an analysis", ids)
                if selected_id:
                    detail = get_analysis(selected_id)
                    if detail:
                        st.markdown("#### Saved analysis")
                        st.code(detail.get("sql_query", ""), language="sql")
                        st.markdown(detail.get("analysis_text", ""))
                        with st.expander("Saved plan and diagnostics"):
                            st.json({
                                "plan": detail.get("plan_json"),
                                "findings": detail.get("findings_json"),
                                "retrieved_docs": detail.get("retrieved_docs_json"),
                                "recommendation_candidates": detail.get("recommendation_candidates_json"),
                            })
        except Exception as exc:
            st.error(f"Could not load analysis history: {type(exc).__name__}: {exc}")

    with tab_approvals:
        try:
            rows = list_approval_history(limit=300)
            if rows:
                st.dataframe(safe_dataframe(rows), use_container_width=True, hide_index=True)
            else:
                st.info("No approval decisions have been recorded.")
        except Exception as exc:
            st.error(f"Could not load approval audit: {type(exc).__name__}: {exc}")

    with tab_validations:
        try:
            rows = list_validation_history(limit=300)
            if rows:
                st.dataframe(safe_dataframe(rows), use_container_width=True, hide_index=True)
            else:
                st.info("No validation results have been recorded.")
        except Exception as exc:
            st.error(f"Could not load validation history: {type(exc).__name__}: {exc}")


if page == "Overview":
    render_overview()
elif page == "Analyze Query":
    render_analysis()
elif page == "Recommendations":
    render_recommendations()
elif page == "History":
    render_history()
