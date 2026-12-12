
from backend.db.metadata import collect_database_metadata


def test_metadata_collection(target_engine):
    metadata = collect_database_metadata(target_engine)

    print("\n========== DATABASE METADATA ==========")

    print("Database:", metadata["database"])
    print("Schemas:", metadata["schemas"])

    print("\nTotal tables:", len(metadata["tables"]))

    # Display all discovered tables
    print("\n========== TABLE SUMMARY ==========")

    for table in metadata["tables"]:
        print(
            f'{table["schema"]}.{table["table"]} | '
            f'Columns: {len(table["columns"])} | '
            f'Approx Rows: {table["approximate_rows"]} | '
            f'Size: {table["total_size_bytes"]} bytes'
        )

    # Inspect one particular table
    film_table = next(
        (
            table for table in metadata["tables"]
            if table["table"] == "film"
        ),
        None
    )

    assert film_table is not None, "Film table not found!"

    print("\n========== FILM TABLE DETAILS ==========")

    print("Columns:")
    for column in film_table["columns"]:
        print(
            column["name"],
            "|",
            column["type"],
            "| Nullable:",
            column["nullable"]
        )

    print("\nPrimary Key:")
    print(film_table["primary_key"])

    print("\nForeign Keys:")
    print(film_table["foreign_keys"])

    print("\nIndexes:")
    print(film_table["indexes"])

    assert metadata["database"] == "performance_lab_test"
    assert len(metadata["tables"]) > 0

    print("\nMetadata collection successful!")


if __name__ == "__main__":
    test_metadata_collection()
