-- Used only by the official PostgreSQL image during first initialization.
\set ON_ERROR_STOP on
SELECT btrim(pg_read_file('/run/secrets/app_password'), E' \t\r\n') AS app_pass \gset
CREATE ROLE flowstack LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE PASSWORD :'app_pass';
\unset app_pass
ALTER DATABASE flowstack OWNER TO flowstack;
REVOKE ALL ON DATABASE flowstack FROM PUBLIC;
GRANT CONNECT, TEMPORARY ON DATABASE flowstack TO flowstack;
