from backend.db.connection import (
    create_target_engine,
    check_target_connection,
)

# Enter your Pagila connection details for this test.
target_engine = create_target_engine(
    host="localhost",
    port=5433,
    database="performance_lab_test",
    username="perf_reader",
    password="Reader@123",
    sslmode="prefer",
)

try:
    result = check_target_connection(target_engine)

    print("\nTARGET DATABASE CONNECTION")
    print("==========================")

    for key, value in result.items():
        print(f"{key}: {value}")

finally:
    target_engine.dispose()