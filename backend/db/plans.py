
import json
import re

from sqlalchemy import text


def validate_sql(sql):
    """
    Accept a single SELECT statement only.
    Reject other statement types and multiple statements.
    """

    if not isinstance(sql, str) or not sql.strip():
        raise ValueError("SQL query cannot be empty.")

    sql = sql.strip()

    # Allow one optional trailing semicolon.
    if sql.endswith(";"):
        sql = sql[:-1].rstrip()

    # Reject multiple statements.
    if ";" in sql:
        raise ValueError("Multiple SQL statements are not allowed.")

    # Initial version supports SELECT statements only.
    if not re.match(r"^SELECT\b", sql, re.IGNORECASE):
        raise ValueError("Only SELECT statements are supported.")

    return sql


def capture_execution_plan(sql, target_engine):
    """
    Capture PostgreSQL execution plan in JSON format.

    Uses a read-only transaction and EXPLAIN without ANALYZE.
    """

    if target_engine is None:
        raise ValueError("A target database engine is required.")

    sql = validate_sql(sql)

    with target_engine.connect() as connection:

        connection.execute(
            text("SET TRANSACTION READ ONLY")
        )

        connection.execute(
            text("""
                SELECT set_config(
                    'statement_timeout',
                    :timeout,
                    true
                )
            """),
            {"timeout": "10s"}
        )

        result = connection.exec_driver_sql(
            f"EXPLAIN (FORMAT JSON) {sql}"
        )

        plan_json = result.scalar_one()

        if isinstance(plan_json, str):
            plan_json = json.loads(plan_json)

        return plan_json

def parse_execution_plan(plan_json):
    """
    Recursively parse PostgreSQL JSON execution plan.

    Extracts scan nodes, joins, sorts, filters,
    relations, estimated rows and costs.
    """

    if isinstance(plan_json, str):
        plan_json = json.loads(plan_json)

    if not isinstance(plan_json, list) or not plan_json:
        raise ValueError("Invalid PostgreSQL JSON execution plan.")

    root = plan_json[0].get("Plan")

    if not isinstance(root, dict):
        raise ValueError("Execution plan does not contain a valid Plan node.")

    nodes = []

    def traverse(node, depth=0, parent=None):

        node_type = node.get("Node Type", "Unknown")

        # Extract relevant information from the current node.
        node_info = {
            "node_type": node_type,
            "parent_node": parent,
            "depth": depth,
            "relation_name": node.get("Relation Name"),
            "alias": node.get("Alias"),
            "startup_cost": node.get("Startup Cost"),
            "total_cost": node.get("Total Cost"),
            "estimated_rows": node.get("Plan Rows"),
            "plan_width": node.get("Plan Width"),
            "filter": node.get("Filter"),
            "index_cond": node.get("Index Cond"),
            "recheck_cond": node.get("Recheck Cond"),
            "join_filter": node.get("Join Filter"),
            "hash_cond": node.get("Hash Cond"),
            "merge_cond": node.get("Merge Cond"),
            "sort_key": node.get("Sort Key"),
            "group_key": node.get("Group Key")
        }

        nodes.append(node_info)

        # Recursively process child nodes.
        for child in node.get("Plans", []):
            traverse(
                child,
                depth + 1,
                node_type
            )

    traverse(root)

    # Classify execution plan nodes.
    scan_nodes = [
        node for node in nodes
        if "Scan" in node["node_type"]
    ]

    join_nodes = [
        node for node in nodes
        if (
            "Join" in node["node_type"]
            or node["node_type"] == "Nested Loop"
        )
    ]

    sort_nodes = [
        node for node in nodes
        if "Sort" in node["node_type"]
    ]

    # Extract filter and condition observations.
    filters = []

    condition_fields = [
        "filter",
        "index_cond",
        "recheck_cond",
        "join_filter",
        "hash_cond",
        "merge_cond"
    ]

    for node in nodes:
        for field in condition_fields:

            condition = node.get(field)

            if condition is not None:
                filters.append({
                    "node_type": node["node_type"],
                    "condition_type": field,
                    "condition": condition
                })

    relations = list({
        node["relation_name"]
        for node in nodes
        if node["relation_name"] is not None
    })

    observations = {
        "node_count": len(nodes),
        "scan_nodes": scan_nodes,
        "join_nodes": join_nodes,
        "sort_nodes": sort_nodes,
        "filters": filters,
        "relations": sorted(relations),
        "root_total_cost": root.get("Total Cost"),
        "root_estimated_rows": root.get("Plan Rows")
    }

    return {
        "nodes": nodes,
        "observations": observations
    }


def analyze_query_plan(sql, target_engine):
    """
    Complete execution plan analysis:
    SQL -> JSON plan -> structured observations.
    """

    plan_json = capture_execution_plan(
        sql,
        target_engine
    )

    parsed_plan = parse_execution_plan(plan_json)

    return {
        "query": sql,
        "raw_plan": plan_json,
        **parsed_plan
    }


# if __name__ == "__main__":

#     sample_query = """
#         SELECT *
#         FROM film
#         WHERE rating = 'PG-13'
#     """

#     result = analyze_query_plan(sample_query)

#     print("\n========== EXECUTION PLAN ==========")

#     print(json.dumps(result["observations"], indent=4))

#     print("\n========== PLAN NODES ==========")

#     for node in result["nodes"]:
#         print(
#             f'{node["node_type"]} | '
#             f'Relation: {node["relation_name"]} | '
#             f'Cost: {node["total_cost"]} | '
#             f'Estimated Rows: {node["estimated_rows"]}'
#         )
