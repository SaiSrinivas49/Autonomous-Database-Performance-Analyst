from typing import TypedDict


class AnalystState(TypedDict, total=False):
    sql_query: str
    plan_analysis: dict
    database_metadata: dict
    target_database: str
    diagnostic_findings: list[dict]
    retrieved_docs: list[dict]
    analysis: str
    recommendation_candidates: list[dict]
    analysis_id: str
