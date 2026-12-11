from sqlalchemy import inspect, text

from backend.db.test_connection import test_engine, verify_test_database
from backend.validation.benchmark import benchmark_query
from backend.validation.sql_generator import (
    generate_index_statement,
    parse_supported_select,
)


def validate_index_recommendation(candidate, repetitions=3):
    """Benchmark an approved index candidate; all DDL is rolled back."""
    if candidate.get("status") != "APPROVED_FOR_TEST":
        raise PermissionError("Recommendation has not been approved for testing.")

    sql_query = candidate.get("sql_query")
    parse_supported_select(sql_query)
    database_info = verify_test_database()

    with test_engine.connect() as connection:
        transaction = connection.begin()
        try:
            # Confirm the live connection still points at the configured test DB.
            actual_db = connection.execute(
                text("SELECT current_database()")
            ).scalar_one()
            if actual_db != database_info["database"]:
                raise RuntimeError("Test database identity changed during validation.")

            inspector = inspect(connection)
            generated = generate_index_statement(candidate, sql_query, inspector, connection.dialect)

            existing_indexes = inspector.get_indexes(
                generated["table"], schema=generated["schema"]
            )
            for index in existing_indexes:
                columns = index.get("column_names") or []
                if columns and columns[0] == generated["column"]:
                    raise ValueError(
                        f"An index ({index.get('name')}) already starts with "
                        f"column {generated['column']!r}; refusing duplicate test index."
                    )

            before = benchmark_query(connection, sql_query, repetitions)
            connection.exec_driver_sql(generated["statement"])
            after = benchmark_query(connection, sql_query, repetitions)

            before_ms = before["median_execution_time_ms"]
            after_ms = after["median_execution_time_ms"]
            improvement_pct = (
                ((before_ms - after_ms) / before_ms) * 100.0
                if before_ms > 0 else None
            )

            if improvement_pct is None:
                verdict = "INCONCLUSIVE"
            elif improvement_pct >= 5.0:
                verdict = "IMPROVED"
            elif improvement_pct <= -5.0:
                verdict = "REGRESSED"
            else:
                verdict = "NO_MATERIAL_CHANGE"

            return {
                "status": "COMPLETED",
                "verdict": verdict,
                "database": database_info["database"],
                "database_user": database_info["user"],
                "operation": generated,
                "before": before,
                "after": after,
                "improvement_pct": improvement_pct,
                "cleanup": "Index creation was rolled back; no persistent test change remains.",
            }
        finally:
            # CREATE INDEX is transactional in PostgreSQL (without CONCURRENTLY).
            # Rollback removes it even if benchmarking raises an exception.
            if transaction.is_active:
                transaction.rollback()
