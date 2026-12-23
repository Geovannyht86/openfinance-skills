-- Least-privilege, read-only login for an MCP server or AI agent.
-- Run as a database owner/admin. Replace :dbname and set the password interactively
-- (psql: \password ofs_readonly) so it never lands in shell history or files.
-- Tested on a disposable PostgreSQL 18 cluster by tests/test_postgres_readonly.sh.

CREATE ROLE ofs_readonly LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOREPLICATION NOBYPASSRLS
  CONNECTION LIMIT 3;
ALTER ROLE ofs_readonly SET default_transaction_read_only = on;  -- second layer; privileges are the first
ALTER ROLE ofs_readonly SET statement_timeout = '15s';
ALTER ROLE ofs_readonly SET idle_in_transaction_session_timeout = '60s';

-- Only this role is touched: nothing is revoked from PUBLIC, so application roles keep working.
GRANT CONNECT ON DATABASE :"dbname" TO ofs_readonly;
GRANT USAGE ON SCHEMA public TO ofs_readonly;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO ofs_readonly;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT ON TABLES TO ofs_readonly;  -- for tables created later by this admin
-- Grant other schemas explicitly; never grant pg_read_server_files, pg_execute_server_program or pg_write_all_data.
-- Residual: PUBLIC normally holds TEMPORARY, so this role can create session-only temp tables
-- (no persistent data). A DBA may run REVOKE TEMPORARY ON DATABASE ... FROM PUBLIC after checking
-- that no application role relies on it.
