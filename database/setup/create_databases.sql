CREATE DATABASE performance_lab;

CREATE DATABASE performance_lab_test;

SELECT
    datname AS database_name
FROM pg_database
WHERE datname IN (
    'performance_lab',
    'performance_lab_test'
)
ORDER BY datname;

CREATE ROLE perf_reader
WITH
    LOGIN
    PASSWORD 'Reader@123';

GRANT CONNECT
ON DATABASE performance_lab
TO perf_reader;