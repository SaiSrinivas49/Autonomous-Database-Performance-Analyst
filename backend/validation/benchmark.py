import statistics
import time

from sqlalchemy import text

from backend.validation.sql_generator import parse_supported_select


def _explain_analyze(connection, sql_query):
    # The query is constrained by parse_supported_select before reaching here.
    result = connection.exec_driver_sql(
        f"EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) {sql_query}"
    ).scalar_one()
    if isinstance(result, str):
        import json
        result = json.loads(result)
    root = result[0]["Plan"]
    return {
        "execution_time_ms": float(result[0].get("Execution Time", 0.0)),
        "planning_time_ms": float(result[0].get("Planning Time", 0.0)),
        "root_node": root.get("Node Type"),
        "total_cost": root.get("Total Cost"),
        "plan_rows": root.get("Plan Rows"),
        "actual_rows": root.get("Actual Rows"),
        "shared_hit_blocks": root.get("Shared Hit Blocks"),
        "shared_read_blocks": root.get("Shared Read Blocks"),
        "raw_plan": result,
    }


def benchmark_query(connection, sql_query, repetitions=3):
    parse_supported_select(sql_query)
    if not isinstance(repetitions, int) or isinstance(repetitions, bool):
        raise ValueError("repetitions must be an integer.")
    if not 3 <= repetitions <= 7:
        raise ValueError("Use between 3 and 7 repetitions.")

    samples = []
    for _ in range(repetitions):
        # PostgreSQL executes the SELECT as part of EXPLAIN ANALYZE.
        # Keep a hard statement timeout for every run.
        connection.execute(text("SET LOCAL statement_timeout = '15s'"))
        samples.append(_explain_analyze(connection, sql_query))

    times = [sample["execution_time_ms"] for sample in samples]
    return {
        "repetitions": repetitions,
        "execution_times_ms": times,
        "median_execution_time_ms": statistics.median(times),
        "min_execution_time_ms": min(times),
        "max_execution_time_ms": max(times),
        "samples": samples,
    }
