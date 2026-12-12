import os

from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL
from sqlalchemy.exc import SQLAlchemyError


# ============================================================
# 1. INTERNAL APPLICATION DATABASE
# ============================================================
# This connection is used by our application to store:
# - Recommendations
# - Approval history
# - Analysis history
# - Validation results
#
# These settings remain in .env.
# They are NOT the user's target database credentials.

load_dotenv()

DB_HOST = os.getenv("DB_HOST")
DB_PORT = os.getenv("DB_PORT", "5432")
DB_NAME = os.getenv("DB_NAME")
DB_USER = os.getenv("DB_USER")
DB_PASSWORD = os.getenv("DB_PASSWORD")

required = {
    "DB_HOST": DB_HOST,
    "DB_NAME": DB_NAME,
    "DB_USER": DB_USER,
    "DB_PASSWORD": DB_PASSWORD,
}

missing = [key for key, value in required.items() if not value]

if missing:
    raise RuntimeError(
        f"Missing application database configuration: {', '.join(missing)}"
    )

try:
    DB_PORT = int(DB_PORT)
except (TypeError, ValueError):
    raise RuntimeError("DB_PORT must be a valid integer.")

if not 1 <= DB_PORT <= 65535:
    raise RuntimeError("DB_PORT must be between 1 and 65535.")

APP_DATABASE_URL = URL.create(
    drivername="postgresql+psycopg",
    username=DB_USER,
    password=DB_PASSWORD,
    host=DB_HOST,
    port=DB_PORT,
    database=DB_NAME,
)

# Existing global engine retained for application database operations.
engine = create_engine(
    APP_DATABASE_URL,
    pool_pre_ping=True,
    connect_args={"connect_timeout": 5},
)


def get_db_connection():
    """Return a connection to the internal application database."""
    return engine.connect()


# ============================================================
# 2. DYNAMIC TARGET DATABASE CONNECTION
# ============================================================
# This connection is created using details supplied by the user
# through the Streamlit dashboard.
#
# The target database is used for:
# - Metadata collection
# - Query-plan analysis
# - Table statistics
# - Slow-query discovery
#
# No target database credentials are stored in .env.


def create_target_engine(
    host,
    port,
    database,
    username,
    password,
    sslmode="prefer",
    connect_timeout=5,
):
    """
    Create a SQLAlchemy engine for a dynamically selected
    PostgreSQL target database.

    Returns:
        SQLAlchemy Engine

    Raises:
        ValueError: If connection details are invalid.
    """

    # Validate required fields.
    required_fields = {
        "host": host,
        "database": database,
        "username": username,
        "password": password,
    }

    missing_fields = [
        key for key, value in required_fields.items()
        if value is None or not str(value).strip()
    ]

    if missing_fields:
        raise ValueError(
            f"Missing connection details: {', '.join(missing_fields)}"
        )

    # Validate port.
    try:
        port = int(port)
    except (TypeError, ValueError):
        raise ValueError("Port must be a valid integer.")

    if not 1 <= port <= 65535:
        raise ValueError("Port must be between 1 and 65535.")

    # Validate SSL mode.
    valid_ssl_modes = {
        "disable",
        "allow",
        "prefer",
        "require",
        "verify-ca",
        "verify-full",
    }

    if sslmode not in valid_ssl_modes:
        raise ValueError("Invalid PostgreSQL SSL mode.")

    # Validate connection timeout.
    if (
        not isinstance(connect_timeout, int)
        or isinstance(connect_timeout, bool)
        or connect_timeout <= 0
    ):
        raise ValueError("Connection timeout must be a positive integer.")

    # Construct URL safely. This handles special characters
    # in usernames and passwords.
    target_url = URL.create(
        drivername="postgresql+psycopg",
        username=username,
        password=password,
        host=host,
        port=port,
        database=database,
        query={"sslmode": sslmode},
    )

    # Create a separate engine for the target database.
    target_engine = create_engine(
        target_url,
        pool_pre_ping=True,
        connect_args={
            "connect_timeout": connect_timeout
        },
    )

    return target_engine


# ============================================================
# 3. TEST TARGET DATABASE CONNECTION
# ============================================================

def check_target_connection(target_engine):
    """
    Verify that the target database connection works.

    Returns basic database information if successful.
    """

    try:
        with target_engine.connect() as connection:

            result = connection.execute(
                text("""
                    SELECT
                        current_database() AS database,
                        current_user AS username,
                        version() AS server_version
                """)
            ).mappings().one()

            return {
                "success": True,
                "database": result["database"],
                "username": result["username"],
                "server_version": result["server_version"],
            }

    except SQLAlchemyError:
        # Do not expose database credentials in error messages.
        raise ConnectionError(
            "Unable to connect to the target PostgreSQL database. "
            "Check the connection details, network access and permissions."
        )


# ============================================================
# 4. GET TARGET DATABASE CONNECTION
# ============================================================

def get_target_connection(target_engine):
    """
    Return a connection to the selected target database.
    """

    return target_engine.connect()