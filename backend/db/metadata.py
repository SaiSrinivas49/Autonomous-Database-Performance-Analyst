from sqlalchemy import inspect, text


def collect_database_metadata(target_engine):
    """
    Collect schemas, tables, columns, constraints, indexes,
    approximate row counts and table sizes from the target DB.
    """

    if target_engine is None:
        raise ValueError("A target database engine is required.")

    metadata = {
        "database": None,
        "schemas": [],
        "tables": []
    }

    # Exclude PostgreSQL system schemas only.
    # Do not exclude 'analyst': it may be a legitimate user schema.
    excluded_schemas = {
        "information_schema"
    }

    with target_engine.connect() as connection:

        inspector = inspect(connection)

        metadata["database"] = connection.execute(
            text("SELECT current_database()")
        ).scalar_one()

        schemas = [
            schema
            for schema in inspector.get_schema_names()
            if schema not in excluded_schemas
            and not schema.startswith("pg_")
        ]

        metadata["schemas"] = schemas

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
              AND n.nspname <> 'information_schema'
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

                column_data = []

                for column in columns:

                    column_data.append({
                        "name": column["name"],
                        "type": str(column["type"]),
                        "nullable": column["nullable"],
                        "default": column.get("default"),
                        "primary_key": (
                            column["name"] in
                            primary_key.get(
                                "constrained_columns", []
                            )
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