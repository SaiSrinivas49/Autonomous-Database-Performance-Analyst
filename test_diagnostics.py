
import pytest

from backend.db.diagnostics import (
    run_diagnostics,
    compare_row_estimates
)


def create_test_metadata():
    return {
        "database": "performance_lab",
        "schemas": ["public"],
        "tables": [
            {
                "schema": "public",
                "table": "film",
                "approximate_rows": 100000,
                "total_size_bytes": 5000000
            },
            {
                "schema": "public",
                "table": "actor",
                "approximate_rows": 50000,
                "total_size_bytes": 2000000
            }
        ]
    }


def create_test_statistics():
    return {
        ("public", "film"): {
            "live_rows": 100000,
            "modifications_since_analyze": 30000,
            "last_analyze": None,
            "last_autoanalyze": None
        },
        ("public", "actor"): {
            "live_rows": 50000,
            "modifications_since_analyze": 0,
            "last_analyze": "2026-12-01",
            "last_autoanalyze": None
        }
    }


def create_test_plan():
    return [
        {
            "Plan": {
                "Node Type": "Nested Loop",
                "Startup Cost": 10.0,
                "Total Cost": 50000.0,
                "Plan Rows": 2000,
                "Plans": [
                    {
                        "Node Type": "Seq Scan",
                        "Schema": "public",
                        "Relation Name": "film",
                        "Plan Rows": 2000,
                        "Total Cost": 100.0,
                        "Filter": "(rating = 'PG-13')"
                    },
                    {
                        "Node Type": "Index Scan",
                        "Schema": "public",
                        "Relation Name": "actor",
                        "Plan Rows": 10,
                        "Total Cost": 20.0,
                        "Index Name": "actor_pkey",
                        "Index Cond": "(actor_id > 0)"
                    }
                ]
            }
        }
    ]


def test_sequential_scan_diagnostic():

    result = run_diagnostics(
        {
            "query": "SELECT * FROM film WHERE rating = 'PG-13'",
            "raw_plan": create_test_plan()
        },
        create_test_metadata(),
        create_test_statistics()
    )

    rule_ids = [
        finding["rule_id"]
        for finding in result["findings"]
    ]

    assert "SEQ_SCAN_LARGE_SELECTIVE" in rule_ids

    print("\nSequential scan diagnostic passed!")


def test_nested_loop_diagnostic():

    result = run_diagnostics(
        {
            "query": "SELECT * FROM film JOIN actor ON true",
            "raw_plan": create_test_plan()
        },
        create_test_metadata(),
        create_test_statistics()
    )

    rule_ids = [
        finding["rule_id"]
        for finding in result["findings"]
    ]

    assert "NESTED_LOOP_REPEATED_WORK" in rule_ids

    print("\nNested loop diagnostic passed!")


def test_statistics_diagnostic():

    result = run_diagnostics(
        {
            "query": "SELECT * FROM film",
            "raw_plan": create_test_plan()
        },
        create_test_metadata(),
        create_test_statistics()
    )

    rule_ids = [
        finding["rule_id"]
        for finding in result["findings"]
    ]

    assert "POSSIBLE_STALE_STATISTICS" in rule_ids

    print("\nStatistics diagnostic passed!")


def test_row_estimate_mismatch():

    result = compare_row_estimates(
        estimated_rows=100,
        actual_rows=10000,
        threshold=10
    )

    assert result is not None
    assert result["mismatch_ratio"] == 100

    print("\nRow estimate mismatch test passed!")


def test_no_row_mismatch():

    result = compare_row_estimates(
        estimated_rows=100,
        actual_rows=110,
        threshold=10
    )

    assert result is None


def test_missing_actual_rows():

    result = compare_row_estimates(
        estimated_rows=100,
        actual_rows=None
    )

    assert result is None


def test_invalid_threshold():

    with pytest.raises(ValueError):
        run_diagnostics(
            {
                "query": "SELECT 1",
                "raw_plan": create_test_plan()
            },
            create_test_metadata(),
            create_test_statistics(),
            thresholds={"large_table_min_rows": -1}
        )


from backend.db.metadata import collect_database_metadata
from backend.db.diagnostics import collect_table_statistics
from backend.db.plans import analyze_query_plan


def test_real_database_diagnostics(target_engine):

    query = """
        SELECT *
        FROM film
        WHERE rating = 'PG-13'
    """

    metadata = collect_database_metadata(target_engine)
    statistics = collect_table_statistics(target_engine)
    plan = analyze_query_plan(query,target_engine)

    result = run_diagnostics(
        analysis_result=plan,
        metadata=metadata,
        table_statistics=statistics
    )

    print("\n========== REAL DATABASE DIAGNOSTICS ==========")

    print("Query:", result["query"])
    print("Total findings:", result["total_findings"])
    print("Severity:", result["severity_counts"])

    for finding in result["findings"]:
        print("\nRule:", finding["rule_id"])
        print("Severity:", finding["severity"])
        print("Title:", finding["title"])
        print("Evidence:", finding["evidence"])
        print("Recommendation:", finding["recommendation"])

    assert "findings" in result
    assert "severity_counts" in result


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s"])
