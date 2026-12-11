
import json

from sqlalchemy import text

from backend.db.app_connection import app_engine


def save_recommendations(
    sql_query,
    analysis_id,
    candidates
):
    """
    Persist candidates without overwriting existing decisions.
    """

    insert_query = text("""
        INSERT INTO analyst.recommendations (
            candidate_id,
            analysis_id,
            sql_query,
            source_rule,
            severity,
            title,
            relation,
            action_type,
            description,
            original_recommendation,
            required_checks
        )
        VALUES (
            :candidate_id,
            :analysis_id,
            :sql_query,
            :source_rule,
            :severity,
            :title,
            :relation,
            :action_type,
            :description,
            :original_recommendation,
            CAST(:required_checks AS JSONB)
        )
        ON CONFLICT (candidate_id) DO NOTHING
    """)

    with app_engine.begin() as connection:

        for candidate in candidates:

            connection.execute(
                insert_query,
                {
                    **candidate,
                    "analysis_id": analysis_id,
                    "sql_query": sql_query,
                    "required_checks": json.dumps(
                        candidate["required_checks"]
                    )
                }
            )

        saved = []

        for candidate in candidates:

            result = connection.execute(
                text("""
                    SELECT *
                    FROM analyst.recommendations
                    WHERE candidate_id = :candidate_id
                """),
                {
                    "candidate_id": candidate["candidate_id"]
                }
            ).mappings().first()

            if result:
                saved.append(dict(result))

    return saved



def list_recommendations(status=None, limit=100):

    if not isinstance(limit, int) or isinstance(limit, bool) or limit < 1:
        raise ValueError("limit must be a positive integer.")

    query = text("""
        SELECT *
        FROM analyst.recommendations
        WHERE (
            CAST(:status AS VARCHAR) IS NULL
            OR status = CAST(:status AS VARCHAR)
        )
        ORDER BY created_at DESC
        LIMIT :limit
    """)

    with app_engine.connect() as connection:

        results = connection.execute(
            query,
            {
                "status": status,
                "limit": limit
            }
        ).mappings().all()

    return [dict(row) for row in results]


def record_decision(
    candidate_id,
    decision,
    decided_by,
    note=None
):

    decision = decision.upper()

    if decision not in ("APPROVE", "REJECT"):
        raise ValueError("Decision must be APPROVE or REJECT.")

    if not decided_by or not decided_by.strip():
        raise ValueError("decided_by cannot be empty.")

    new_status = (
        "APPROVED_FOR_TEST"
        if decision == "APPROVE"
        else "REJECTED"
    )

    with app_engine.begin() as connection:

        current = connection.execute(
            text("""
                SELECT status
                FROM analyst.recommendations
                WHERE candidate_id = :candidate_id
                FOR UPDATE
            """),
            {
                "candidate_id": candidate_id
            }
        ).mappings().first()

        if current is None:
            raise LookupError("Recommendation not found.")

        previous_status = current["status"]

        if previous_status != "PENDING_REVIEW":
            raise ValueError(
                f"Recommendation already processed: {previous_status}"
            )

        connection.execute(
            text("""
                UPDATE analyst.recommendations
                SET status = :new_status,
                    decided_by = :decided_by,
                    decision_note = :note,
                    updated_at = NOW()
                WHERE candidate_id = :candidate_id
            """),
            {
                "new_status": new_status,
                "decided_by": decided_by,
                "note": note,
                "candidate_id": candidate_id
            }
        )

        connection.execute(
            text("""
                INSERT INTO analyst.approval_history (
                    candidate_id,
                    previous_status,
                    new_status,
                    decision,
                    decided_by,
                    decision_note
                )
                VALUES (
                    :candidate_id,
                    :previous_status,
                    :new_status,
                    :decision,
                    :decided_by,
                    :note
                )
            """),
            {
                "candidate_id": candidate_id,
                "previous_status": previous_status,
                "new_status": new_status,
                "decision": decision,
                "decided_by": decided_by,
                "note": note
            }
        )

    return {
        "candidate_id": candidate_id,
        "previous_status": previous_status,
        "status": new_status,
        "decided_by": decided_by
    }


def get_approval_history(candidate_id):

    with app_engine.connect() as connection:

        results = connection.execute(
            text("""
                SELECT *
                FROM analyst.approval_history
                WHERE candidate_id = :candidate_id
                ORDER BY created_at ASC
            """),
            {
                "candidate_id": candidate_id
            }
        ).mappings().all()

    return [dict(row) for row in results]
