
from sqlalchemy import text, inspect

from backend.db.connection import engine


def test_database_connection():
    with engine.connect() as connection:

        # Verify connection identity
        result = connection.execute(
            text("""
                SELECT
                    current_database(),
                    current_user,
                    version()
            """)
        )

        database, user, version = result.fetchone()

        print("\n========== CONNECTION SUCCESS ==========")
        print("Database:", database)
        print("User:", user)
        print("Version:", version)

        # Retrieve available tables
        inspector = inspect(engine)

        tables = inspector.get_table_names(
            schema="public"
        )

        print("\n========== PAGILA TABLES ==========")

        for table in tables:
            print(table)

        print("\nTotal tables:", len(tables))

        # Basic validation
        assert database == "performance_lab"
        assert user == "perf_reader"
        assert len(tables) > 0

        print("\nAll checks passed!")


if __name__ == "__main__":
    try:
        test_database_connection()
    finally:
        engine.dispose()
