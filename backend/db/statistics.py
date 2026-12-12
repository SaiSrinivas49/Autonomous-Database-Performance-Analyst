
from sqlalchemy import text

# Only these columns can be used for sorting.
# This prevents arbitrary SQL from entering ORDER BY.
SORT_COLUMNS = {
    "total_time": "total_exec_time",
    "mean_time": "mean_exec_time",
    "max_time": "max_exec_time",
    "calls": "calls",
    "rows": "rows",
}


def discover_slow_queries(
    target_engine=None,
    limit=20,
    sort_by="total_time",
    min_calls=1,
    min_mean_time=0.0
):
    if target_engine is None:
        raise ValueError("A target database engine is required.")
    """
    Retrieve expensive queries from pg_stat_statements.

    Parameters:
        limit: Maximum number of queries to return.
        sort_by: total_time, mean_time, max_time,
                 calls or rows.
        min_calls: Minimum number of executions.
        min_mean_time: Minimum average execution time (ms).

    Returns:
        List of dictionaries containing query statistics.
    """

    if not isinstance(limit, int) or isinstance(limit, bool) or limit <= 0:
        raise ValueError("limit must be a positive integer")

    if not isinstance(min_calls, int) or isinstance(min_calls, bool) or min_calls < 0:
        raise ValueError("min_calls must be a non-negative integer")

    if sort_by not in SORT_COLUMNS:
        raise ValueError(
            f"Invalid sort_by. Choose from: {list(SORT_COLUMNS)}"
        )

    if min_mean_time < 0:
        raise ValueError("min_mean_time cannot be negative")

    sort_column = SORT_COLUMNS[sort_by]

    query = text(f"""
        SELECT
            queryid,
            query,
            calls,
            total_exec_time,
            mean_exec_time,
            min_exec_time,
            max_exec_time,
            rows,
            shared_blks_hit,
            shared_blks_read,
            temp_blks_written

        FROM pg_stat_statements

        WHERE dbid = (
            SELECT oid
            FROM pg_database
            WHERE datname = current_database()
        )
        AND calls >= :min_calls
        AND mean_exec_time >= :min_mean_time
        AND query IS NOT NULL

        ORDER BY {sort_column} DESC NULLS LAST

        LIMIT :limit
    """)

    if target_engine is None:
        raise ValueError("A target database engine is required.")

    with target_engine.connect() as connection:

        # Verify extension availability
        extension_exists = connection.execute(
            text("""
                SELECT EXISTS (
                    SELECT 1
                    FROM pg_extension
                    WHERE extname = 'pg_stat_statements'
                )
            """)
        ).scalar_one()

        if not extension_exists:
            raise RuntimeError(
                "pg_stat_statements is not enabled "
                "in the current database."
            )

        result = connection.execute(
            query,
            {
                "min_calls": min_calls,
                "min_mean_time": min_mean_time,
                "limit": limit
            }
        )

        return [
            dict(row)
            for row in result.mappings().all()
        ]


# if __name__ == "__main__":

#     queries = discover_slow_queries(
#         limit=10,
#         sort_by="total_time"
#     )

#     print("\n========== TOP EXPENSIVE QUERIES ==========")

#     if not queries:
#         print("No query statistics found.")
#     else:
#         for index, query in enumerate(queries, start=1):

#             print(f"\nQuery #{index}")
#             print("Query ID:", query["queryid"])
#             print("Calls:", query["calls"])
#             print("Total Time:", round(query["total_exec_time"], 3), "ms")
#             print("Mean Time:", round(query["mean_exec_time"], 3), "ms")
#             print("Max Time:", round(query["max_exec_time"], 3), "ms")
#             print("Rows:", query["rows"])
#             print("SQL:", query["query"])
