import uuid

from backend.validation.recommendations import build_recommendation_candidates
from backend.validation.repository import save_recommendations


# This is a controlled smoke-test candidate, not a claim that diagnostics
# discovered a real production issue. It exercises the approval/validation path.
sql_query = "SELECT * FROM film WHERE rental_duration = 7;"
analysis_id = str(uuid.uuid4())

synthetic_finding = {
    "rule_id": "SEQ_SCAN_LARGE_SELECTIVE",
    "severity": "MEDIUM",
    "title": "Milestone 2 controlled index-validation test",
    "relation": "public.film",
    "recommendation": (
        "Controlled test only: evaluate an index on rental_duration "
        "against the isolated Pagila test database."
    ),
}

candidates = build_recommendation_candidates(
    [synthetic_finding],
    sql_query=sql_query,
    analysis_id=analysis_id,
)
saved = save_recommendations(sql_query, analysis_id, candidates)

if not saved:
    raise RuntimeError("Test candidate was not persisted.")

print("CONTROLLED TEST CANDIDATE CREATED")
print("Candidate ID:", saved[0]["candidate_id"])
print("Status:", saved[0]["status"])
print("Action:", saved[0]["action_type"])
print("Query:", saved[0]["sql_query"])
print("\nApprove this candidate using: python -m backend.validation.approval")
