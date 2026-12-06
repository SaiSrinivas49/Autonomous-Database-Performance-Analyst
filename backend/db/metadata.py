
from sqlalchemy import inspect, text

from backend.db.connection import engine


def collect_database_metadata():
    """
    Collect database schemas, tables, columns, constraints,
    indexes, approximate row counts and table sizes.
    """

    metadata = {
        "database": None,
        "schemas": [],
        "tables": []
    }

    with engine.connect() as connection:

        inspector = inspect(connection)

        # 1. Database name
        metadata["database"] = connection.execute(
            text("SELECT current_database()")
        ).scalar_one()

        # 2. Identify user-defined schemas
        schemas = [
            schema
            for schema in inspector.get_schema_names()
            if schema != "information_schema"
            and not schema.startswith("pg_")
        ]

        metadata["schemas"] = schemas

        # 3. Collect approximate row counts and table sizes
        stats_query = text("""
            SELECT
                n.nspname AS schema_name,
                c.relname AS table_name,
                GREATEST(c.reltuples, 0)::BIGINT
                    AS approximate_rows,
                pg_total_relation_size(c.oid)
                    AS total_size_bytes
            FROM pg_class c
            JOIN pg_namespace n
                ON n.oid = c.relnamespace
            WHERE c.relkind IN ('r', 'p')
              AND n.nspname NOT IN (
                  'information_schema'
              )
              AND n.nspname NOT LIKE 'pg_%'
        """)

        stats_result = connection.execute(stats_query)

        table_stats = {
            (row.schema_name, row.table_name): {
                "approximate_rows": row.approximate_rows,
                "total_size_bytes": row.total_size_bytes
            }
            for row in stats_result
        }

        # 4. Collect metadata for every table
        for schema in schemas:

            table_names = inspector.get_table_names(
                schema=schema
            )

            for table_name in table_names:

                columns = inspector.get_columns(
                    table_name,
                    schema=schema
                )

                primary_key = inspector.get_pk_constraint(
                    table_name,
                    schema=schema
                )

                foreign_keys = inspector.get_foreign_keys(
                    table_name,
                    schema=schema
                )

                indexes = inspector.get_indexes(
                    table_name,
                    schema=schema
                )

                unique_constraints = (
                    inspector.get_unique_constraints(
                        table_name,
                        schema=schema
                    )
                )

                check_constraints = (
                    inspector.get_check_constraints(
                        table_name,
                        schema=schema
                    )
                )

                # Convert column metadata into
                # simple, JSON-friendly dictionaries
                column_data = []

                for column in columns:
                    column_data.append({
                        "name": column["name"],
                        "type": str(column["type"]),
                        "nullable": column["nullable"],
                        "default": column.get("default"),
                        "primary_key": (
                            column["name"] in
                            primary_key.get("constrained_columns", [])
                        )
                    })

                stats = table_stats.get(
                    (schema, table_name),
                    {}
                )

                table_info = {
                    "schema": schema,
                    "table": table_name,
                    "columns": column_data,
                    "primary_key": primary_key,
                    "foreign_keys": foreign_keys,
                    "indexes": indexes,
                    "unique_constraints": unique_constraints,
                    "check_constraints": check_constraints,
                    "approximate_rows": stats.get(
                        "approximate_rows", 0
                    ),
                    "total_size_bytes": stats.get(
                        "total_size_bytes", 0
                    )
                }

                metadata["tables"].append(table_info)

    return metadata


if __name__ == "__main__":
    import json

    result = collect_database_metadata()

    print(json.dumps(result, indent=4, default=str))
