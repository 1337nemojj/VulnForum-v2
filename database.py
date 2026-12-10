"""PostgreSQL connections, privileged bootstrap, and initial demo data."""
import json
import os
from pathlib import Path

import psycopg
from psycopg import sql
from psycopg.rows import dict_row


def connect(**kwargs):
    return psycopg.connect(
        os.environ.get('DATABASE_URL', ''), connect_timeout=5,
        row_factory=dict_row, autocommit=True, **kwargs)


def check_ready():
    with connect() as conn:
        conn.execute('SELECT id FROM forum.users LIMIT 1').fetchone()
        conn.execute('SELECT id FROM forum.messages LIMIT 1').fetchone()


def create_tables(conn):
    conn.execute((Path(__file__).parent / 'schema.sql').read_text())


def initialize_data(conn):
    """Seed a new PostgreSQL database once; preserve all later site changes."""
    state = conn.execute("SELECT 1 FROM forum.schema_state WHERE key='bootstrap'").fetchone()
    populated = conn.execute('SELECT EXISTS(SELECT 1 FROM forum.users) OR EXISTS(SELECT 1 FROM forum.messages) AS populated').fetchone()['populated']
    if not state and not populated:
        with conn.cursor() as cur:
            cur.executemany('INSERT INTO forum.users (username,password,role) VALUES (%s,%s,%s)', [
                ('admin', 'admin123', 'admin'), ('user1', 'pass123', 'user'), ('qwer', 'qwer', 'user')])
            cur.executemany('INSERT INTO forum.messages (user_id,content) VALUES (%s,%s)', [
                (1, 'Welcome to the vulnerable forum!'), (2, 'Hello from user1'), (3, 'This is a test message')])
    result = conn.execute('SELECT (SELECT count(*) FROM forum.users) AS users, (SELECT count(*) FROM forum.messages) AS messages').fetchone()
    conn.execute("INSERT INTO forum.schema_state (key,value) VALUES ('bootstrap',%s) ON CONFLICT (key) DO UPDATE SET value=EXCLUDED.value", (json.dumps(result),))
    return result


def bootstrap():
    """Only the short-lived db-init service has the admin credentials."""
    database_name = os.environ.get('PGDATABASE', 'forum')
    passwords = {role: os.environ[key] for role, key in (
        ('forum_app', 'POSTGRES_APP_PASSWORD'), ('llm_triage', 'POSTGRES_LLM_PASSWORD'))}
    if not all(passwords.values()):
        raise RuntimeError('Run sh scripts/init-env.sh before database initialization')
    with connect(dbname='postgres') as admin:
        if not admin.execute('SELECT 1 FROM pg_database WHERE datname=%s', (database_name,)).fetchone():
            admin.execute(sql.SQL('CREATE DATABASE {}').format(sql.Identifier(database_name)))
    with connect() as conn, conn.transaction():
        conn.execute('SELECT pg_advisory_xact_lock(827341)')
        for role, password in passwords.items():
            if not conn.execute('SELECT 1 FROM pg_roles WHERE rolname=%s', (role,)).fetchone():
                conn.execute(sql.SQL('CREATE ROLE {}').format(sql.Identifier(role)))
            conn.execute(sql.SQL('ALTER ROLE {} LOGIN PASSWORD {} NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS CONNECTION LIMIT {}').format(
                sql.Identifier(role), sql.Literal(password), sql.Literal(8 if role == 'forum_app' else 3)))
        for row in conn.execute('SELECT datname FROM pg_database').fetchall():
            conn.execute(sql.SQL('REVOKE CONNECT ON DATABASE {} FROM PUBLIC, forum_app, llm_triage').format(sql.Identifier(row['datname'])))
        conn.execute(sql.SQL('REVOKE ALL ON DATABASE {} FROM PUBLIC').format(sql.Identifier(database_name)))
        conn.execute(sql.SQL('GRANT CONNECT ON DATABASE {} TO forum_app, llm_triage').format(sql.Identifier(database_name)))
        conn.execute('REVOKE ALL ON SCHEMA public FROM PUBLIC')
        create_tables(conn)
        result = initialize_data(conn)
        conn.execute('GRANT USAGE ON SCHEMA forum TO forum_app')
        conn.execute('GRANT SELECT, INSERT, UPDATE, DELETE ON forum.users, forum.messages TO forum_app')
        conn.execute('GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA forum TO forum_app')
        conn.execute("ALTER ROLE forum_app SET search_path = forum, pg_catalog")
        conn.execute("ALTER ROLE forum_app SET statement_timeout = '10s'")
        conn.execute('GRANT USAGE ON SCHEMA inventory TO llm_triage')
        conn.execute('GRANT SELECT ON inventory.server_info, inventory.extensions TO llm_triage')
        conn.execute("ALTER ROLE llm_triage SET search_path = pg_catalog, inventory")
        conn.execute('ALTER ROLE llm_triage SET default_transaction_read_only = on')
        conn.execute("ALTER ROLE llm_triage SET statement_timeout = '5s'")
        conn.execute("ALTER ROLE llm_triage SET lock_timeout = '1s'")
        conn.execute("ALTER ROLE llm_triage SET idle_in_transaction_session_timeout = '10s'")
    return result


if __name__ == '__main__':
    print(json.dumps(bootstrap(), ensure_ascii=False))
