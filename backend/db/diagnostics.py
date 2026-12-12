
from sqlalchemy import text


DEFAULT_THRESHOLDS = {
    "large_table_min_rows": 10000,
    "selective_filter_ratio": 0.10,
    "severe_selectivity_ratio": 0.01,
    "expensive_sort_min_rows": 10000,
    "expensive_sort_min_cost": 1000,
    "nested_loop_min_outer_rows": 1000,
    "nested_loop_min_inner_cost": 10,
    "nested_loop_min_cost_proxy": 10000,
    "row_estimate_mismatch_ratio": 10,
    "statistics_min_modifications": 1000,
    "statistics_modification_ratio": 0.20,
}


def collect_table_statistics(target_engine):
    """
    Retrieve PostgreSQL table-level statistics
    from the selected target database.
    """

    if target_engine is None:
        raise ValueError("A target database engine is required.")

    query = text("""
        SELECT
            schemaname,
            relname AS table_name,
            n_live_tup,
            n_mod_since_analyze,
            last_analyze,
            last_autoanalyze
        FROM pg_stat_user_tables
    """)

    with target_engine.connect() as connection:

        result = connection.execute(query)

        return {
            (row.schemaname, row.table_name): {
                "live_rows": row.n_live_tup,
                "modifications_since_analyze": (
                    row.n_mod_since_analyze
                ),
                "last_analyze": row.last_analyze,
                "last_autoanalyze": row.last_autoanalyze,
            }
            for row in result
        }

def _get_plan_root(raw_plan):
    """Extract and validate the root JSON plan node."""

    if isinstance(raw_plan, str):
        import json
        raw_plan = json.loads(raw_plan)

    if not isinstance(raw_plan, list) or not raw_plan:
        raise ValueError("Invalid execution plan.")

    root = raw_plan[0].get("Plan")

    if not isinstance(root, dict):
        raise ValueError("Execution plan has no valid root node.")

    return root


def _iter_plan_nodes(node, parent=None, depth=0):
    """Recursively traverse execution plan nodes."""

    yield node, parent, depth

    for child in node.get("Plans", []):
        yield from _iter_plan_nodes(
            child,
            parent=node,
            depth=depth + 1
        )


def _add_diagnostic(
    results,
    rule_id,
    severity,
    title,
    message,
    evidence,
    recommendation,
    relation=None
):
    """Add a standardized diagnostic result."""

    results.append({
        "rule_id": rule_id,
        "severity": severity,
        "title": title,
        "message": message,
        "evidence": evidence,
        "recommendation": recommendation,
        "relation": relation
    })


def compare_row_estimates(
    estimated_rows,
    actual_rows,
    threshold=10
):
    """
    Compare estimated and actual row counts.

    Returns mismatch information only when
    actual execution measurements are available.
    """

    if estimated_rows is None or actual_rows is None:
        return None

    estimated = float(estimated_rows)
    actual = float(actual_rows)

    if estimated < 0 or actual < 0:
        return None

    if estimated == 0:
        if actual == 0:
            return None
        ratio = float("inf")
    elif actual == 0:
        ratio = float("inf")
    else:
        ratio = max(
            estimated / actual,
            actual / estimated
        )

    if ratio >= threshold:
        return {
            "estimated_rows": estimated,
            "actual_rows": actual,
            "mismatch_ratio": ratio
        }

    return None


def run_diagnostics(
    analysis_result,
    metadata,
    table_statistics=None,
    thresholds=None,
    target_engine=None
):
    """
    Execute deterministic PostgreSQL performance checks.

    Inputs:
        analysis_result: Result from analyze_query_plan()
        metadata: Result from collect_database_metadata()
        table_statistics: Optional PostgreSQL table statistics
        thresholds: Optional custom diagnostic thresholds

    Returns:
        Structured diagnostic findings.
    """

    config = DEFAULT_THRESHOLDS.copy()

    if thresholds:
        unknown = set(thresholds) - set(config)
        if unknown:
            raise ValueError(
                f"Unknown diagnostic thresholds: {sorted(unknown)}"
            )
        config.update(thresholds)

    if any(
        value < 0
        for value in config.values()
    ):
        raise ValueError("Thresholds cannot be negative.")

    raw_plan = analysis_result.get("raw_plan")

    if raw_plan is None:
        raise ValueError("Analysis result has no raw execution plan.")

    root = _get_plan_root(raw_plan)

    # Retrieve table statistics if not supplied.
    # Retrieve statistics from the selected target database.
    if table_statistics is None:

        if target_engine is not None:
            table_statistics = collect_table_statistics(
                target_engine
            )
        else:
            # Other diagnostic rules can still run,
            # but the stale-statistics rule has no input.
            table_statistics = {}
            
    # Build metadata lookup by relation name.
    metadata_lookup = {}

    for table in metadata.get("tables", []):
        key = (
            table["schema"],
            table["table"]
        )
        metadata_lookup[key] = table

    findings = []

    # Track all relations used by the execution plan.
    # Identify every relation referenced by the plan,
# including relations accessed through indexes.

    referenced_relations = set()

    for node, parent, depth in _iter_plan_nodes(root):

        relation = node.get("Relation Name")
        schema = node.get("Schema")

        if not relation:
            continue

        if schema and (schema, relation) in metadata_lookup:
            referenced_relations.add((schema, relation))

        elif not schema:
            matches = [
                key for key in metadata_lookup
                if key[1] == relation
            ]

            if len(matches) == 1:
                referenced_relations.add(matches[0])

    # ----------------------------------------
    # RULE 1: Sequential scans on large tables
    # ----------------------------------------

    for node, parent, depth in _iter_plan_nodes(root):

        node_type = node.get("Node Type", "")

        if node_type not in (
            "Seq Scan",
            "Parallel Seq Scan"
        ):
            continue

        relation = node.get("Relation Name")
        schema = node.get("Schema")
        filter_condition = node.get("Filter")

        if not relation:
            continue

        if schema:
            table = metadata_lookup.get((schema, relation))
        else:
            matches = [
                value
                for (schema_name, table_name), value
                in metadata_lookup.items()
                if table_name == relation
            ]
            table = matches[0] if len(matches) == 1 else None

        if table is None:
            continue

        referenced_relations.add(
            (table["schema"], relation)
        )

        approximate_rows = table.get(
            "approximate_rows", 0
        )

        estimated_rows = node.get("Plan Rows")

        if approximate_rows < config["large_table_min_rows"]:
            continue

        if not filter_condition or estimated_rows is None:
            continue

        selectivity = (
            estimated_rows / approximate_rows
            if approximate_rows > 0
            else 1
        )

        if selectivity <= config["selective_filter_ratio"]:

            severity = (
                "high"
                if selectivity <= config["severe_selectivity_ratio"]
                else "medium"
            )

            _add_diagnostic(
                findings,
                "SEQ_SCAN_LARGE_SELECTIVE",
                severity,
                "Sequential scan on large relation",
                (
                    f"PostgreSQL estimates that the filter "
                    f"returns {selectivity:.2%} of the "
                    f"table's approximate rows."
                ),
                {
                    "node_type": node_type,
                    "approximate_table_rows": approximate_rows,
                    "estimated_result_rows": estimated_rows,
                    "estimated_selectivity": selectivity,
                    "filter": filter_condition,
                    "total_cost": node.get("Total Cost")
                },
                (
                    "Inspect existing indexes, filter selectivity "
                    "and planner statistics. Evaluate an index "
                    "only through a controlled experiment."
                ),
                relation
            )

    # ----------------------------------------
    # RULE 2: Estimated vs actual row mismatch
    # ----------------------------------------

    for node, parent, depth in _iter_plan_nodes(root):

        if "Actual Rows" not in node:
            continue

        mismatch = compare_row_estimates(
            node.get("Plan Rows"),
            node.get("Actual Rows"),
            config["row_estimate_mismatch_ratio"]
        )

        if mismatch:

            _add_diagnostic(
                findings,
                "ROW_ESTIMATE_MISMATCH",
                "high",
                "Estimated and actual rows differ",
                (
                    "The planner's estimated row count differs "
                    "significantly from the measured row count."
                ),
                {
                    **mismatch,
                    "node_type": node.get("Node Type"),
                    "relation": node.get("Relation Name"),
                    "actual_loops": node.get("Actual Loops")
                },
                (
                    "Inspect column statistics, data distribution "
                    "and filter selectivity. Consider ANALYZE or "
                    "extended statistics where appropriate."
                ),
                node.get("Relation Name")
            )

    # ----------------------------------------
    # RULE 3: Expensive sorts
    # ----------------------------------------

    for node, parent, depth in _iter_plan_nodes(root):

        node_type = node.get("Node Type", "")

        if "Sort" not in node_type:
            continue

        estimated_rows = node.get("Plan Rows", 0)
        total_cost = node.get("Total Cost", 0)

        if (
            estimated_rows >= config["expensive_sort_min_rows"]
            and total_cost >= config["expensive_sort_min_cost"]
        ):

            _add_diagnostic(
                findings,
                "EXPENSIVE_SORT",
                "medium",
                "Potentially expensive sort",
                (
                    "A sort operation processes a large estimated "
                    "number of rows and has a high estimated cost."
                ),
                {
                    "node_type": node_type,
                    "estimated_rows": estimated_rows,
                    "total_cost": total_cost,
                    "sort_key": node.get("Sort Key")
                },
                (
                    "Inspect sort keys, filtering conditions "
                    "and whether an appropriate index could "
                    "avoid or reduce sorting."
                )
            )

    # ----------------------------------------
    # RULE 4: Repeated nested-loop work
    # ----------------------------------------

    for node, parent, depth in _iter_plan_nodes(root):

        if node.get("Node Type") != "Nested Loop":
            continue

        children = node.get("Plans", [])

        if len(children) < 2:
            continue

        outer = children[0]
        inner = children[1]

        outer_rows = outer.get("Plan Rows", 0)
        inner_cost = inner.get("Total Cost", 0)
        repeated_cost_proxy = outer_rows * inner_cost

        # This is a heuristic proxy, not measured runtime.
        repeated_cost_proxy = outer_rows * inner_cost

        if (
            outer_rows >= config["nested_loop_min_outer_rows"]
            and inner_cost >= config["nested_loop_min_inner_cost"]
            and repeated_cost_proxy >= config["nested_loop_min_cost_proxy"]
        ):

            _add_diagnostic(
                findings,
                "NESTED_LOOP_REPEATED_WORK",
                "medium",
                "Potentially expensive nested loop",
                (
                    "The inner operation may be repeated for "
                    "a large estimated number of outer rows."
                ),
                {
                    "outer_node": outer.get("Node Type"),
                    "outer_estimated_rows": outer_rows,
                    "inner_node": inner.get("Node Type"),
                    "inner_total_cost": inner_cost,
                    "estimated_repeated_cost_proxy": (
                        repeated_cost_proxy
                    )
                },
                (
                    "Inspect join conditions, available indexes "
                    "and estimated row counts. Compare alternative "
                    "plans under controlled conditions."
                )
            )

    # ----------------------------------------
    # RULE 5: Possible statistics issues
    # ----------------------------------------

    for schema, relation in referenced_relations:

        stats = table_statistics.get(
            (schema, relation)
        )

        if not stats:
            continue

        live_rows = stats.get("live_rows") or 0

        modifications = (
            stats.get("modifications_since_analyze") or 0
        )

        analyzed = (
            stats.get("last_analyze") is not None
            or stats.get("last_autoanalyze") is not None
        )

        modification_ratio = (
            modifications / live_rows
            if live_rows > 0
            else 0
        )

        stale_statistics = (
            modifications >= config["statistics_min_modifications"]
            and modification_ratio >= (
                config["statistics_modification_ratio"]
            )
        )

        missing_statistics = (
            not analyzed
            and live_rows >= config["large_table_min_rows"]
        )

        if stale_statistics or missing_statistics:

            _add_diagnostic(
                findings,
                "POSSIBLE_STALE_STATISTICS",
                "medium",
                "Table statistics may need refreshing",
                (
                    "PostgreSQL statistics may be outdated "
                    "or unavailable for this relation."
                ),
                {
                    "live_rows": live_rows,
                    "modifications_since_analyze": modifications,
                    "modification_ratio": modification_ratio,
                    "last_analyze": stats.get("last_analyze"),
                    "last_autoanalyze": stats.get("last_autoanalyze")
                },
                (
                    "Inspect the table's statistics and consider "
                    "running ANALYZE in a controlled maintenance "
                    "operation."
                ),
                relation
            )

    # ----------------------------------------
    # Final report
    # ----------------------------------------

    severity_counts = {
        severity: sum(
            finding["severity"] == severity
            for finding in findings
        )
        for severity in ("high", "medium", "low")
    }

    return {
        "query": analysis_result.get("query"),
        "total_findings": len(findings),
        "severity_counts": severity_counts,
        "findings": findings
    }
