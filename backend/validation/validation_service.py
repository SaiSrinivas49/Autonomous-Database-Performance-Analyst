import json
from datetime import datetime, timezone

from sqlalchemy import text

from backend.db.app_connection import app_engine
from backend.validation.executor import validate_index_recommendation


def _load_candidate(candidate_id):
    with app_engine.connect() as connection:
        row = connection.execute(
            text("""
                SELECT candidate_id, analysis_id, sql_query, source_rule,
                       severity, title, relation, action_type, description,
                       status, decided_by
                FROM analyst.recommendations
                WHERE candidate_id = :candidate_id
            """),
            {"candidate_id": candidate_id},
        ).mappings().first()
    if row is None:
        raise LookupError("Recommendation not found.")
    return dict(row)


def _persist_result(candidate_id, result):
    with app_engine.begin() as connection:
        connection.execute(
            text("""
                INSERT INTO analyst.validation_results (
                    candidate_id, status, verdict, database_name,
                    improvement_pct, result_json, error_message
                )
                VALUES (
                    :candidate_id, :status, :verdict, :database_name,
                    :improvement_pct, CAST(:result_json AS JSONB), :error_message
                )
            """),
            {
                "candidate_id": candidate_id,
                "status": result.get("status", "FAILED"),
                "verdict": result.get("verdict"),
                "database_name": result.get("database"),
                "improvement_pct": result.get("improvement_pct"),
                "result_json": json.dumps(result, default=str),
                "error_message": result.get("error"),
            },
        )


def validate_recommendation(candidate_id, repetitions=3):
    candidate = _load_candidate(candidate_id)

    if candidate["status"] != "APPROVED_FOR_TEST":
        raise PermissionError(
            "Only APPROVED_FOR_TEST recommendations can enter validation."
        )

    try:
        if candidate["action_type"] != "REVIEW_INDEX_CANDIDATE":
            result = {
                "status": "UNSUPPORTED",
                "verdict": "MANUAL_VALIDATION_REQUIRED",
                "error": (
                    f"Milestone 2 currently automates REVIEW_INDEX_CANDIDATE; "
                    f"{candidate['action_type']} is not executed."
                ),
            }
        else:
            result = validate_index_recommendation(
                candidate,
                repetitions=repetitions,
            )
    except Exception as exc:
        result = {
            "status": "FAILED",
            "verdict": "VALIDATION_FAILED",
            "error": f"{type(exc).__name__}: {exc}",
            "database": None,
        }

    _persist_result(candidate_id, result)
    return result


def list_validation_results(candidate_id=None, limit=50):
    if not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= 500:
        raise ValueError("limit must be between 1 and 500.")

    with app_engine.connect() as connection:
        rows = connection.execute(
            text("""
                SELECT validation_id, candidate_id, status, verdict,
                       database_name, improvement_pct, error_message, created_at
                FROM analyst.validation_results
                WHERE (:candidate_id IS NULL OR candidate_id = :candidate_id)
                ORDER BY created_at DESC
                LIMIT :limit
            """),
            {"candidate_id": candidate_id, "limit": limit},
        ).mappings().all()
    return [dict(row) for row in rows]


def print_validation_result(result):
    print("\nVALIDATION RESULT")
    print("=" * 60)
    for key in ("status", "verdict", "database", "improvement_pct", "error", "cleanup"):
        if key in result:
            print(f"{key}: {result[key]}")
