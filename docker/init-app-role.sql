-- LearnFlow AI - Create non-superuser application DB role [C-4]
-- This script runs once at postgres container startup via docker-entrypoint-initdb.d.
-- The 'learnflow' superuser is used only for migrations.
-- The 'learnflow_app' role is used by the API and worker containers at runtime.

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT FROM pg_catalog.pg_roles WHERE rolname = 'learnflow_app'
    ) THEN
        CREATE ROLE learnflow_app WITH LOGIN PASSWORD 'learnflow_app';
    END IF;
END
$$;

-- Grant connect on the database
GRANT CONNECT ON DATABASE learnflow TO learnflow_app;

-- Grant usage on the public schema
GRANT USAGE ON SCHEMA public TO learnflow_app;

-- Grant DML on all current tables
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO learnflow_app;

-- Ensure future tables created by learnflow (migration user) are also accessible
ALTER DEFAULT PRIVILEGES FOR ROLE learnflow IN SCHEMA public
    GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO learnflow_app;

-- Grant usage on sequences (needed for serial/generated PKs)
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO learnflow_app;

ALTER DEFAULT PRIVILEGES FOR ROLE learnflow IN SCHEMA public
    GRANT USAGE, SELECT ON SEQUENCES TO learnflow_app;

-- Explicitly: learnflow_app must NOT have SUPERUSER or BYPASSRLS
-- (these are denied by default; this comment is a contract assertion)
-- Verify with:
--   SELECT rolsuper, rolbypassrls FROM pg_roles WHERE rolname = 'learnflow_app';
-- Expected: f | f
