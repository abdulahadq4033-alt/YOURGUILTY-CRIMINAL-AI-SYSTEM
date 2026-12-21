-- YOURGUILTY PostgreSQL initialization script
-- Creates least-privilege roles and isolates Hidden Truth schema `truth` from `app` (INV-03).
-- Role passwords come from the container environment (APP_DB_PASSWORD,
-- TRUTH_DB_PASSWORD, EVAL_DB_PASSWORD); no credentials are stored in this file.

\getenv app_password APP_DB_PASSWORD
\getenv truth_password TRUTH_DB_PASSWORD
\getenv eval_password EVAL_DB_PASSWORD

CREATE EXTENSION IF NOT EXISTS pgcrypto;

SELECT format('CREATE ROLE app LOGIN PASSWORD %L', :'app_password')
WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'app')\gexec
SELECT format('CREATE ROLE truth_rw LOGIN PASSWORD %L', :'truth_password')
WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'truth_rw')\gexec
SELECT format('CREATE ROLE readonly_eval LOGIN PASSWORD %L', :'eval_password')
WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'readonly_eval')\gexec

-- Application schema permissions (`app` owns runtime migrations in `public`)
GRANT USAGE, CREATE ON SCHEMA public TO app;
GRANT USAGE ON SCHEMA public TO readonly_eval;
ALTER DEFAULT PRIVILEGES FOR ROLE app IN SCHEMA public
    GRANT SELECT ON TABLES TO readonly_eval;

-- Isolated Hidden Truth schema (`truth_rw` only; `app` has zero privileges)
CREATE SCHEMA IF NOT EXISTS truth AUTHORIZATION truth_rw;

REVOKE ALL ON SCHEMA truth FROM PUBLIC;
REVOKE ALL ON SCHEMA truth FROM app;
REVOKE ALL ON ALL TABLES IN SCHEMA truth FROM PUBLIC;
REVOKE ALL ON ALL TABLES IN SCHEMA truth FROM app;
REVOKE ALL ON ALL SEQUENCES IN SCHEMA truth FROM PUBLIC;
REVOKE ALL ON ALL SEQUENCES IN SCHEMA truth FROM app;

GRANT USAGE, CREATE ON SCHEMA truth TO truth_rw;
GRANT USAGE ON SCHEMA truth TO readonly_eval;

-- Ensure future objects created by truth_rw in schema `truth` remain inaccessible to `app`
ALTER DEFAULT PRIVILEGES FOR ROLE truth_rw IN SCHEMA truth
    REVOKE ALL ON TABLES FROM PUBLIC;
ALTER DEFAULT PRIVILEGES FOR ROLE truth_rw IN SCHEMA truth
    REVOKE ALL ON TABLES FROM app;
ALTER DEFAULT PRIVILEGES FOR ROLE truth_rw IN SCHEMA truth
    REVOKE ALL ON SEQUENCES FROM PUBLIC;
ALTER DEFAULT PRIVILEGES FOR ROLE truth_rw IN SCHEMA truth
    REVOKE ALL ON SEQUENCES FROM app;

ALTER DEFAULT PRIVILEGES FOR ROLE truth_rw IN SCHEMA truth
    GRANT SELECT ON TABLES TO readonly_eval;
