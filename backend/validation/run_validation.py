from backend.validation.validation_service import (
    print_validation_result,
    validate_recommendation,
)

if __name__ == "__main__":
    candidate_id = input("Enter APPROVED_FOR_TEST candidate ID: ").strip()
    result = validate_recommendation(candidate_id, repetitions=3)
    print_validation_result(result)
