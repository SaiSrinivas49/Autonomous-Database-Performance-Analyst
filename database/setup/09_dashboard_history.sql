
BEGIN;

CREATE SCHEMA IF NOT EXISTS analyst AUTHORIZATION postgres;

CREATE TABLE IF NOT EXISTS analyst.validation_results (
    validation_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    candidate_id VARCHAR(64) NOT NULL
        REFERENCES analyst.recommendations(candidate_id),
    status VARCHAR(30) NOT NULL,
    verdict VARCHAR(40),
    database_name VARCHAR(128),
    improvement_pct DOUBLE PRECISION,
    result_json JSONB NOT NULL DEFAULT '{}'::jsonb,
    error_message TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_validation_results_created_at
    ON analyst.validation_results (created_at DESC);

CREATE INDEX IF NOT EXISTS idx_validation_results_candidate
    ON analyst.validation_results (candidate_id, created_at DESC);

CREATE TABLE IF NOT EXISTS analyst.analysis_history (
    analysis_id UUID PRIMARY KEY,
    sql_query TEXT NOT NULL,
    analysis_text TEXT NOT NULL,
    plan_json JSONB NOT NULL DEFAULT '{}'::jsonb,
    findings_json JSONB NOT NULL DEFAULT '[]'::jsonb,
    retrieved_docs_json JSONB NOT NULL DEFAULT '[]'::jsonb,
    recommendation_candidates_json JSONB NOT NULL DEFAULT '[]'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_analysis_history_created_at
    ON analyst.analysis_history (created_at DESC);

REVOKE ALL ON analyst.validation_results FROM PUBLIC;
REVOKE ALL ON analyst.analysis_history FROM PUBLIC;

GRANT USAGE ON SCHEMA analyst TO perf_app;

GRANT SELECT, INSERT
    ON analyst.validation_results TO perf_app;

GRANT SELECT, INSERT
    ON analyst.analysis_history TO perf_app;

GRANT USAGE, SELECT
    ON SEQUENCE analyst.validation_results_validation_id_seq TO perf_app;

COMMIT;
