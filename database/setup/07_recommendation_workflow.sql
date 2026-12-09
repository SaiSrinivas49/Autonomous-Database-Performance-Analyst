CREATE ROLE perf_app
WITH LOGIN
PASSWORD 'replace_with_your_own_password'
NOSUPERUSER
NOCREATEDB
NOCREATEROLE;


-- Allow the application role to connect.
GRANT CONNECT ON DATABASE performance_lab TO perf_app;

-- Create a dedicated schema owned by the database administrator.
CREATE SCHEMA IF NOT EXISTS analyst AUTHORIZATION postgres;

-- Recommendations table.
CREATE TABLE IF NOT EXISTS analyst.recommendations (
    candidate_id VARCHAR(64) PRIMARY KEY,

    analysis_id UUID NOT NULL,

    sql_query TEXT NOT NULL,

    source_rule VARCHAR(100) NOT NULL,

    severity VARCHAR(20),

    title TEXT NOT NULL,

    relation TEXT,

    action_type VARCHAR(100) NOT NULL,

    description TEXT NOT NULL,

    original_recommendation TEXT,

    required_checks JSONB NOT NULL DEFAULT '[]'::jsonb,

    status VARCHAR(30) NOT NULL DEFAULT 'PENDING_REVIEW'
        CHECK (
            status IN (
                'PENDING_REVIEW',
                'APPROVED_FOR_TEST',
                'REJECTED'
            )
        ),

    decided_by VARCHAR(100),

    decision_note TEXT,

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Approval/rejection audit history.
CREATE TABLE IF NOT EXISTS analyst.approval_history (
    history_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    candidate_id VARCHAR(64) NOT NULL
        REFERENCES analyst.recommendations(candidate_id),

    previous_status VARCHAR(30) NOT NULL,

    new_status VARCHAR(30) NOT NULL,

    decision VARCHAR(20) NOT NULL
        CHECK (decision IN ('APPROVE', 'REJECT')),

    decided_by VARCHAR(100) NOT NULL,

    decision_note TEXT,

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Restrict access to the application schema.
REVOKE ALL ON SCHEMA analyst FROM PUBLIC;
REVOKE ALL ON ALL TABLES IN SCHEMA analyst FROM PUBLIC;

GRANT USAGE ON SCHEMA analyst TO perf_app;

-- The application can create and update recommendations.
GRANT SELECT, INSERT, UPDATE
ON analyst.recommendations TO perf_app;

-- The application can read and append audit records.
-- It cannot update or delete audit history.
GRANT SELECT, INSERT
ON analyst.approval_history TO perf_app;

GRANT USAGE, SELECT
ON ALL SEQUENCES IN SCHEMA analyst TO perf_app;
