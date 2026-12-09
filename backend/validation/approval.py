
from backend.validation.repository import (
    list_recommendations,
    record_decision,
    get_approval_history
)


def approve_recommendation(
    candidate_id,
    decided_by,
    note=None
):
    return record_decision(
        candidate_id,
        "APPROVE",
        decided_by,
        note
    )


def reject_recommendation(
    candidate_id,
    decided_by,
    note=None
):
    return record_decision(
        candidate_id,
        "REJECT",
        decided_by,
        note
    )


def main():

    print("\nPENDING RECOMMENDATIONS")
    print("=" * 70)

    pending = list_recommendations(
        status="PENDING_REVIEW"
    )

    if not pending:
        print("No pending recommendations.")
        return

    for item in pending:

        print(f"\nID: {item['candidate_id']}")
        print(f"Title: {item['title']}")
        print(f"Rule: {item['source_rule']}")
        print(f"Action: {item['action_type']}")
        print(f"Relation: {item['relation']}")
        print(f"Description: {item['description']}")

        print("\nRequired checks:")

        for check in item["required_checks"]:
            print(f"  - {check}")

        print("-" * 70)

    candidate_id = input(
        "\nEnter candidate ID to review: "
    ).strip()

    decision = input(
        "Enter decision (A = Approve, R = Reject): "
    ).strip().upper()

    decided_by = input(
        "Enter reviewer identifier: "
    ).strip()

    note = input(
        "Enter decision note (optional): "
    ).strip()

    try:

        if decision == "A":

            result = approve_recommendation(
                candidate_id,
                decided_by,
                note
            )

        elif decision == "R":

            result = reject_recommendation(
                candidate_id,
                decided_by,
                note
            )

        else:
            print("Invalid decision.")
            return

        print("\nDecision recorded successfully!")
        print(result)

        print("\nAUDIT HISTORY")
        print("=" * 70)

        history = get_approval_history(candidate_id)

        for entry in history:
            print(
                f"{entry['decision']} | "
                f"{entry['previous_status']} -> "
                f"{entry['new_status']} | "
                f"{entry['decided_by']} | "
                f"{entry['created_at']}"
            )

    except (ValueError, LookupError) as error:
        print(f"\nUnable to record decision: {error}")


if __name__ == "__main__":
    main()
