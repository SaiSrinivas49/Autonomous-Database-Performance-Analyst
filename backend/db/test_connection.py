import os

from dotenv import load_dotenv
from sqlalchemy import URL, create_engine, text

load_dotenv()


def _required(name):
    value = os.getenv(name)
    if not value:
        raise EnvironmentError(
            f"{name} is missing. Configure the separate test database credentials."
        )
    return value


def build_test_engine():
    """Build a connection exclusively for the isolated validation database."""
    url = URL.create(
        drivername="postgresql+psycopg",
        username=_required("TEST_DB_USER"),
        password=_required("TEST_DB_PASSWORD"),
        host=os.getenv("TEST_DB_HOST", "localhost"),
        port=int(os.getenv("TEST_DB_PORT", "5433")),
        database=_required("TEST_DB_NAME"),
    )
    return create_engine(
        url,
        pool_pre_ping=True,
        pool_size=2,
        max_overflow=0,
        connect_args={"connect_timeout": 5},
    )


test_engine = build_test_engine()


def verify_test_database():
    with test_engine.connect() as connection:
        row = connection.execute(
            text("SELECT current_database(), current_user")
        ).one()
    database, user = row
    expected = os.getenv("TEST_DB_NAME")
    if database != expected:
        raise RuntimeError(
            f"Safety check failed: connected to {database!r}, expected {expected!r}."
        )
    return {"database": database, "user": user}
