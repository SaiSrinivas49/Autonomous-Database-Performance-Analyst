
from sqlalchemy import text

from backend.db.app_connection import app_engine


try:
    with app_engine.connect() as connection:

        user = connection.execute(
            text("SELECT current_user")
        ).scalar_one()

        database = connection.execute(
            text("SELECT current_database()")
        ).scalar_one()

        print("Application database connection successful!")
        print("User:", user)
        print("Database:", database)

except Exception as error:
    print("Application database connection failed!")
    print(error)
