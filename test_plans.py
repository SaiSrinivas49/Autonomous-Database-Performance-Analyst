
import pytest

from backend.db.plans import (
    validate_sql,
    capture_execution_plan,
    parse_execution_plan,
    analyze_query_plan
)


# 1. Test SQL validation
def test_sql_validation():

    query = "SELECT * FROM film"

    assert validate_sql(query) == query

    assert validate_sql(
        "SELECT * FROM film;"
    ) == "SELECT * FROM film"

    with pytest.raises(ValueError):
        validate_sql("DELETE FROM film")

    with pytest.raises(ValueError):
        validate_sql("SELECT * FROM film; DROP TABLE film")

    with pytest.raises(ValueError):
        validate_sql("")


# 2. Test recursive parsing independently
def test_recursive_plan_parsing():

    sample_plan = [
        {
            "Plan": {
                "Node Type": "Hash Join",
                "Startup Cost": 10.0,
                "Total Cost": 50.0,
                "Plan Rows": 100,
                "Plan Width": 20,
                "Hash Cond": "(a.id = b.id)",

                "Plans": [
                    {
                        "Node Type": "Seq Scan",
                        "Relation Name": "film",
                        "Alias": "a",
                        "Startup Cost": 0.0,
                        "Total Cost": 20.0,
                        "Plan Rows": 100,
                        "Plan Width": 10,
                        "Filter": "(rating = 'PG-13')"
                    },
                    {
                        "Node Type": "Hash",
                        "Startup Cost": 5.0,
                        "Total Cost": 15.0,
                        "Plan Rows": 50,
                        "Plan Width": 10,

                        "Plans": [
                            {
                                "Node Type": "Index Scan",
                                "Relation Name": "actor",
                                "Alias": "b",
                                "Startup Cost": 0.5,
                                "Total Cost": 10.0,
                                "Plan Rows": 50,
                                "Plan Width": 10,
                                "Index Name": "actor_pkey",
                                "Index Cond": "(id > 0)"
                            }
                        ]
                    }
                ]
            }
        }
    ]

    result = parse_execution_plan(sample_plan)

    nodes = result["nodes"]
    observations = result["observations"]

    assert observations["node_count"] == 4

    assert len(observations["scan_nodes"]) == 2
    assert len(observations["join_nodes"]) == 1

    assert "film" in observations["relations"]
    assert "actor" in observations["relations"]

    assert nodes[0]["node_type"] == "Hash Join"
    assert nodes[1]["depth"] == 1
    assert nodes[3]["depth"] == 2

    assert observations["root_total_cost"] == 50.0

    print("\nRecursive parsing test successful!")


# 3. Test actual PostgreSQL execution plan
def test_real_execution_plan(target_engine):

    query = """
        SELECT *
        FROM film
        WHERE rating = 'PG-13'
    """

    result = analyze_query_plan(query, target_engine)

    assert result["raw_plan"] is not None
    assert result["nodes"]
    assert result["observations"]["node_count"] > 0

    print("\n========== REAL EXECUTION PLAN ==========")

    print("Nodes:", result["observations"]["node_count"])
    print("Relations:", result["observations"]["relations"])

    for node in result["nodes"]:
        print(
            node["node_type"],
            "| Relation:", node["relation_name"],
            "| Cost:", node["total_cost"],
            "| Rows:", node["estimated_rows"]
        )


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s"])
