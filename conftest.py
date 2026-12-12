import os
import pytest

from dotenv import load_dotenv
from backend.db.connection import create_target_engine

load_dotenv()

@pytest.fixture(scope="session")
def target_engine():
    engine = create_target_engine(
        host=os.getenv("TEST_DB_HOST", "localhost"),
        port=int(os.getenv("TEST_DB_PORT", "5433")),
        database=os.getenv("TEST_DB_NAME", "performance_lab_test"),
        username=os.getenv("TEST_DB_USER"),
        password=os.getenv("TEST_DB_PASSWORD"),
        sslmode=os.getenv("TEST_DB_SSLMODE", "prefer")
    )

    yield engine
    engine.dispose()