-- Allow access to the public schema
GRANT USAGE ON SCHEMA public
TO perf_reader;

-- Read existing tables
GRANT SELECT ON ALL TABLES IN SCHEMA public
TO perf_reader;

-- Read sequences where needed
GRANT SELECT ON ALL SEQUENCES IN SCHEMA public
TO perf_reader;

-- Automatically grant SELECT on future tables
ALTER DEFAULT PRIVILEGES
FOR ROLE postgres
IN SCHEMA public
GRANT SELECT ON TABLES TO perf_reader;

SELECT
    rolname,
    rolcanlogin,
    rolsuper,
    rolcreatedb,
    rolcreaterole
FROM pg_roles
WHERE rolname = 'perf_reader';

CREATE EXTENSION IF NOT EXISTS pg_stat_statements;

SELECT
    extname,
    extversion
FROM pg_extension
WHERE extname = 'pg_stat_statements';

SELECT *
FROM pg_stat_statements
LIMIT 5;

GRANT pg_read_all_stats TO perf_reader;

SELECT COUNT(*) FROM film;

SELECT COUNT(*) FROM actor;

SELECT COUNT(*) FROM customer;

SELECT COUNT(*) FROM rental;

SELECT COUNT(*) FROM inventory;

SELECT COUNT(*) FROM payment;

SELECT
    schemaname,
    COUNT(*) AS table_count
FROM pg_tables
WHERE schemaname IN ('public', 'legacy')
GROUP BY schemaname;

GRANT USAGE ON SCHEMA public, legacy
TO perf_reader;

GRANT SELECT ON ALL TABLES IN SCHEMA public, legacy
TO perf_reader;

GRANT SELECT ON ALL SEQUENCES IN SCHEMA public, legacy
TO perf_reader;

ANALYZE;