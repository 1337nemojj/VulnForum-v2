CREATE SCHEMA IF NOT EXISTS forum AUTHORIZATION postgres;
CREATE TABLE IF NOT EXISTS forum.users (
    id BIGSERIAL PRIMARY KEY,
    username TEXT UNIQUE NOT NULL,
    password TEXT NOT NULL,
    role TEXT DEFAULT 'user',
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS forum.messages (
    id BIGSERIAL PRIMARY KEY,
    user_id BIGINT NOT NULL REFERENCES forum.users(id),
    content TEXT NOT NULL,
    timestamp TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS forum.schema_state (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE SCHEMA IF NOT EXISTS inventory AUTHORIZATION postgres;
CREATE OR REPLACE VIEW inventory.server_info WITH (security_invoker = true) AS
SELECT pg_catalog.version() AS version,
       pg_catalog.current_setting('server_version') AS server_version,
       pg_catalog.current_setting('server_version_num') AS server_version_num,
       pg_catalog.current_setting('server_encoding') AS server_encoding;
CREATE OR REPLACE VIEW inventory.extensions WITH (security_invoker = true) AS
SELECT extname AS name, extversion AS version FROM pg_catalog.pg_extension;
