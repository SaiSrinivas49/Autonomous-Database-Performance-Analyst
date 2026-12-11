-- Run as postgres in performance_lab (NOT performance_lab_test).
-- This stores audit/results only; it does not change Pagila tables.

CREATE TABLE IF NOT EXISTS analyst.validation_results (
    validation_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    candidate_id VARCHAR(64) NOT NULL
        REFERENCES analyst.recommendations(candidate_id),
    status VARCHAR(24) NOT NULL
        CHECK (status IN ('COMPLETED', 'FAILED', 'UNSUPPORTED')),
    verdict VARCHAR(40),
    database_name TEXT,
    improvement_pct DOUBLE PRECISION,
    result_json JSONB NOT NULL DEFAULT '{}'::jsonb,
    error_message TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

REVOKE ALL ON analyst.validation_results FROM PUBLIC;
GRANT SELECT, INSERT ON analyst.validation_results TO perf_app;
GRANT USAGE, SELECT ON SEQUENCE analyst.validation_results_validation_id_seq TO perf_app;
