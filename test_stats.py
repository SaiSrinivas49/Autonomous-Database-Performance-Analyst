
import pytest

from backend.db.statistics import discover_slow_queries
from backend.db.connection import engine


def test_slow_query_discovery(target_engine):

    print("\n========== TOTAL TIME RANKING ==========")

    queries = discover_slow_queries(
        target_engine=target_engine,
        limit=10,
        sort_by="total_time"
    )

    print("Queries discovered:", len(queries))

    for query in queries:
        print(
            f'ID: {query["queryid"]} | '
            f'Calls: {query["calls"]} | '
            f'Total: {query["total_exec_time"]:.3f} ms | '
            f'Mean: {query["mean_exec_time"]:.3f} ms'
        )

    # Verify descending total execution time
    times = [q["total_exec_time"] for q in queries]
    assert times == sorted(times, reverse=True)

    print("\n========== MEAN TIME RANKING ==========")

    mean_queries = discover_slow_queries(
        target_engine=target_engine,
        limit=10,
        sort_by="mean_time"
    )

    means = [q["mean_exec_time"] for q in mean_queries]
    assert means == sorted(means, reverse=True)

    print("\n========== FREQUENCY RANKING ==========")

    frequent_queries = discover_slow_queries(
        target_engine=target_engine,
        limit=10,
        sort_by="calls"
    )

    calls = [q["calls"] for q in frequent_queries]
    assert calls == sorted(calls, reverse=True)

    print("\nAll statistics checks passed!")


def test_invalid_sorting():
    with pytest.raises(ValueError):
        discover_slow_queries(sort_by="invalid_column")


def test_invalid_limit():
    with pytest.raises(ValueError):
        discover_slow_queries(limit=0)


def test_minimum_execution_filter(target_engine):
    queries = discover_slow_queries(
        target_engine=target_engine,
        limit=10,
        min_calls=5,
        min_mean_time=1
    )

    for query in queries:
        assert query["calls"] >= 5
        assert query["mean_exec_time"] >= 1


if __name__ == "__main__":
    try:
        test_slow_query_discovery()
    finally:
        engine.dispose()
