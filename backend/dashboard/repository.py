import json

from sqlalchemy import text

from backend.db.app_connection import app_engine


def _json(value):
    return json.dumps(value, default=str, ensure_ascii=False)


def save_analysis_result(result):
    analysis_id = result.get("analysis_id")
    if not analysis_id:
        raise ValueError("Analysis result does not contain analysis_id.")

    plan = result.get("plan_analysis", {})
    statement = text("""
        INSERT INTO analyst.analysis_history (
            analysis_id, sql_query, analysis_text, plan_json,
            findings_json, retrieved_docs_json,
            recommendation_candidates_json
        )
        VALUES (
            CAST(:analysis_id AS UUID), :sql_query, :analysis_text,
            CAST(:plan_json AS JSONB), CAST(:findings_json AS JSONB),
            CAST(:retrieved_docs_json AS JSONB),
            CAST(:recommendation_candidates_json AS JSONB)
        )
        ON CONFLICT (analysis_id) DO NOTHING
    """)

    with app_engine.begin() as connection:
        connection.execute(statement, {
            "analysis_id": analysis_id,
            "sql_query": result.get("sql_query", ""),
            "analysis_text": result.get("analysis", ""),
            "plan_json": _json(plan),
            "findings_json": _json(result.get("diagnostic_findings", [])),
            "retrieved_docs_json": _json(result.get("retrieved_docs", [])),
            "recommendation_candidates_json": _json(result.get("recommendation_candidates", [])),
        })


def get_dashboard_metrics():
    query = text("""
        SELECT
            (SELECT COUNT(*) FROM analyst.analysis_history) AS analyses,
            (SELECT COUNT(*) FROM analyst.recommendations) AS recommendations,
            (SELECT COUNT(*) FROM analyst.recommendations WHERE status = 'PENDING_REVIEW') AS pending,
            (SELECT COUNT(*) FROM analyst.recommendations WHERE status = 'APPROVED_FOR_TEST') AS approved,
            (SELECT COUNT(*) FROM analyst.recommendations WHERE status = 'REJECTED') AS rejected,
            (SELECT COUNT(*) FROM analyst.validation_results WHERE status = 'COMPLETED') AS successful_validations,
            (SELECT COUNT(*) FROM analyst.validation_results WHERE verdict = 'IMPROVED') AS improved,
            COALESCE(
                (SELECT AVG(improvement_pct) FROM analyst.validation_results
                 WHERE status = 'COMPLETED' AND improvement_pct IS NOT NULL),
                0
            ) AS average_improvement
    """)
    with app_engine.connect() as connection:
        row = connection.execute(query).mappings().one()
    return dict(row)


def list_recent_analyses(limit=50):
    if not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= 500:
        raise ValueError("limit must be between 1 and 500.")
    with app_engine.connect() as connection:
        rows = connection.execute(text("""
            SELECT analysis_id, sql_query, created_at
            FROM analyst.analysis_history
            ORDER BY created_at DESC
            LIMIT :limit
        """), {"limit": limit}).mappings().all()
    return [dict(row) for row in rows]


def get_analysis(analysis_id):
    with app_engine.connect() as connection:
        row = connection.execute(text("""
            SELECT analysis_id, sql_query, analysis_text, plan_json,
                   findings_json, retrieved_docs_json,
                   recommendation_candidates_json, created_at
            FROM analyst.analysis_history
            WHERE analysis_id = CAST(:analysis_id AS UUID)
        """), {"analysis_id": analysis_id}).mappings().first()
    return dict(row) if row else None


def list_approval_history(limit=100):
    if not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= 500:
        raise ValueError("limit must be between 1 and 500.")
    with app_engine.connect() as connection:
        rows = connection.execute(text("""
            SELECT h.history_id, h.candidate_id, r.title,
                   h.previous_status, h.new_status, h.decision,
                   h.decided_by, h.decision_note, h.created_at
            FROM analyst.approval_history AS h
            JOIN analyst.recommendations AS r
              ON r.candidate_id = h.candidate_id
            ORDER BY h.created_at DESC
            LIMIT :limit
        """), {"limit": limit}).mappings().all()
    return [dict(row) for row in rows]


def list_validation_history(limit=100):
    if not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= 500:
        raise ValueError("limit must be between 1 and 500.")
    with app_engine.connect() as connection:
        rows = connection.execute(text("""
            SELECT v.validation_id, v.candidate_id, r.title,
                   v.status, v.verdict, v.database_name,
                   v.improvement_pct, v.error_message, v.created_at
            FROM analyst.validation_results AS v
            JOIN analyst.recommendations AS r
              ON r.candidate_id = v.candidate_id
            ORDER BY v.created_at DESC
            LIMIT :limit
        """), {"limit": limit}).mappings().all()
    return [dict(row) for row in rows]
