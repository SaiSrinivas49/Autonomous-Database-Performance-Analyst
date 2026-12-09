
import hashlib


# Only explicitly recognized diagnostic rules are mapped
# to known recommendation categories.

RECOMMENDATION_POLICIES = {

    "SEQ_SCAN_LARGE_SELECTIVE": {
        "action_type": "REVIEW_INDEX_CANDIDATE",
        "description": (
            "Investigate whether an appropriate index "
            "could improve the sequential scan."
        ),
        "checks": [
            "Identify the filtered columns.",
            "Check existing indexes.",
            "Evaluate predicate selectivity.",
            "Check whether the index would benefit other queries."
        ]
    },

    "POSSIBLE_STALE_STATISTICS": {
        "action_type": "REVIEW_ANALYZE",
        "description": (
            "Investigate whether refreshing table statistics "
            "could improve query planning."
        ),
        "checks": [
            "Inspect table modification statistics.",
            "Check the last ANALYZE timestamp.",
            "Evaluate whether statistics are outdated."
        ]
    },

    "EXPENSIVE_SORT": {
        "action_type": "REVIEW_SORT_OPTIMIZATION",
        "description": (
            "Investigate whether an appropriate index or "
            "query restructuring could reduce sorting cost."
        ),
        "checks": [
            "Inspect the sort keys.",
            "Check existing indexes.",
            "Evaluate whether sorting is necessary."
        ]
    },

    "NESTED_LOOP_REPEATED_WORK": {
        "action_type": "REVIEW_JOIN_OPTIMIZATION",
        "description": (
            "Investigate whether the nested-loop join "
            "is performing excessive repeated work."
        ),
        "checks": [
            "Inspect join conditions.",
            "Inspect the inner relation's access path.",
            "Evaluate suitable indexes and alternative join plans."
        ]
    },

    "ROW_ESTIMATE_MISMATCH": {
        "action_type": "REVIEW_CARDINALITY_ESTIMATES",
        "description": (
            "Investigate inaccurate row-count estimates "
            "and their effect on query planning."
        ),
        "checks": [
            "Compare estimated and actual row counts.",
            "Inspect table statistics.",
            "Investigate data distribution and column statistics."
        ]
    }
}


def generate_candidate_id(
    rule_id,
    relation,
    sql_query="",
    analysis_id=""
):
    normalized_query = " ".join(
        sql_query.lower().split()
    )

    identifier = (
        f"{analysis_id}|{normalized_query}|"
        f"{rule_id}|{relation or 'unknown'}"
    )

    return hashlib.sha256(
        identifier.encode("utf-8")
    ).hexdigest()[:16]


def build_recommendation_candidates(
    findings,
    sql_query="",
    analysis_id=""
):

    if not isinstance(findings, list):
        raise ValueError("Findings must be a list.")

    candidates = []
    seen = set()

    for finding in findings:

        if not isinstance(finding, dict):
            raise ValueError(
                "Each finding must be a dictionary."
            )

        rule_id = finding.get("rule_id", "UNKNOWN_RULE")
        relation = finding.get("relation")

        policy = RECOMMENDATION_POLICIES.get(rule_id)

        if policy:
            action_type = policy["action_type"]
            description = policy["description"]
            checks = policy["checks"]
        else:
            action_type = "MANUAL_REVIEW"
            description = (
                "This finding has no predefined recommendation policy."
            )
            checks = [
                "Review the diagnostic evidence.",
                "Determine an appropriate remediation manually."
            ]

        candidate_id = generate_candidate_id(
            rule_id,
            relation,
            sql_query,
            analysis_id
        )

        if candidate_id in seen:
            continue

        seen.add(candidate_id)

        candidates.append({
            "candidate_id": candidate_id,
            "analysis_id": analysis_id,
            "source_rule": rule_id,
            "severity": finding.get("severity", "UNKNOWN"),
            "title": finding.get("title", "Untitled finding"),
            "relation": relation,
            "action_type": action_type,
            "description": description,
            "original_recommendation": finding.get(
                "recommendation", ""
            ),
            "required_checks": checks,
            "requires_human_approval": True,
            "execution_allowed": False,
            "status": "PENDING_REVIEW"
        })

    return candidates



if __name__ == "__main__":

    sample_findings = [
        {
            "rule_id": "SEQ_SCAN_LARGE_SELECTIVE",
            "severity": "HIGH",
            "title": "Potentially inefficient sequential scan",
            "relation": "public.film",
            "recommendation": (
                "Investigate whether an index could improve performance."
            )
        },
        {
            "rule_id": "POSSIBLE_STALE_STATISTICS",
            "severity": "MEDIUM",
            "title": "Possible stale table statistics",
            "relation": "public.film",
            "recommendation": (
                "Consider refreshing table statistics."
            )
        },
        {
            "rule_id": "UNKNOWN_RULE",
            "severity": "LOW",
            "title": "Unknown diagnostic finding",
            "relation": "public.film"
        }
    ]

    candidates = build_recommendation_candidates(
        sample_findings
    )

    print("\nRECOMMENDATION CANDIDATES")
    print("=" * 60)

    for candidate in candidates:

        print(f"\nCandidate: {candidate['candidate_id']}")
        print(f"Rule: {candidate['source_rule']}")
        print(f"Action: {candidate['action_type']}")
        print(f"Description: {candidate['description']}")
        print(f"Relation: {candidate['relation']}")
        print(f"Status: {candidate['status']}")
        print(
            f"Human approval required: "
            f"{candidate['requires_human_approval']}"
        )
        print(
            f"Execution allowed: "
            f"{candidate['execution_allowed']}"
        )
