
import os

from dotenv import load_dotenv
from sqlalchemy import create_engine, URL


load_dotenv()


def create_app_engine():

    required = [
        "APP_DB_USER",
        "APP_DB_PASSWORD"
    ]

    missing = [
        key for key in required
        if not os.getenv(key)
    ]

    if missing:
        raise EnvironmentError(
            f"Missing application database settings: {missing}"
        )

    url = URL.create(
        drivername="postgresql+psycopg",
        username=os.getenv("APP_DB_USER"),
        password=os.getenv("APP_DB_PASSWORD"),
        host=os.getenv("APP_DB_HOST", "localhost"),
        port=int(os.getenv("APP_DB_PORT", "5433")),
        database=os.getenv(
            "APP_DB_NAME",
            "performance_lab"
        )
    )

    return create_engine(
        url,
        pool_pre_ping=True,
        connect_args={"connect_timeout": 5}
    )


app_engine = create_app_engine()
