CREATE EXTENSION IF NOT EXISTS pg_stat_statements;

GRANT USAGE ON SCHEMA public, legacy
TO perf_reader;

GRANT SELECT ON ALL TABLES IN SCHEMA public, legacy
TO perf_reader;

GRANT SELECT ON ALL SEQUENCES IN SCHEMA public, legacy
TO perf_reader;

ANALYZE;