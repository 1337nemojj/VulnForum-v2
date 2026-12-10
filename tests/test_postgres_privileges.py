"""Verify live role permissions without granting the LLM Docker/admin access."""
import os
import unittest
import psycopg
from psycopg.rows import dict_row


class PrivilegesTests(unittest.TestCase):
    def llm(self):
        return psycopg.connect(user='llm_triage', password=os.environ['POSTGRES_LLM_PASSWORD'], autocommit=True, row_factory=dict_row)

    def test_metadata_and_role_defaults(self):
        with self.llm() as conn:
            self.assertEqual(conn.execute('SELECT current_user AS name').fetchone()['name'], 'llm_triage')
            self.assertEqual(conn.execute('SHOW default_transaction_read_only').fetchone()['default_transaction_read_only'], 'on')
            self.assertEqual(conn.execute('SHOW statement_timeout').fetchone()['statement_timeout'], '5s')
            self.assertTrue(conn.execute('SELECT * FROM inventory.server_info').fetchone()['server_version'])
            self.assertTrue(conn.execute('SELECT * FROM inventory.extensions').fetchall())
            self.assertEqual(conn.execute("SELECT datname FROM pg_database WHERE datallowconn AND datname<>current_database() AND has_database_privilege(current_user,oid,'CONNECT')").fetchall(), [])
            self.assertEqual(conn.execute('SELECT count(*) AS n FROM pg_auth_members WHERE member=(SELECT oid FROM pg_roles WHERE rolname=current_user)').fetchone()['n'], 0)
            flags = conn.execute('SELECT rolsuper,rolcreatedb,rolcreaterole,rolreplication,rolbypassrls,rolconnlimit FROM pg_roles WHERE rolname=current_user').fetchone()
            self.assertEqual(list(flags.values()), [False,False,False,False,False,3])

    def test_llm_cannot_read_app_data_or_write_even_with_read_only_disabled(self):
        queries = [
            'SELECT * FROM forum.users',
            "INSERT INTO forum.users(username,password) VALUES ('forbidden','forbidden')",
            'CREATE TABLE public.llm_forbidden(id integer)',
            'CREATE TEMP TABLE llm_forbidden(id integer)',
            'SELECT rolpassword FROM pg_authid',
            'SET ROLE postgres',
            'SET ROLE forum_app',
            'CREATE ROLE llm_forbidden',
            'CREATE EXTENSION hstore',
        ]
        for query in queries:
            with self.subTest(query=query), self.llm() as conn:
                conn.execute('SET default_transaction_read_only=off')
                with self.assertRaises(psycopg.errors.InsufficientPrivilege):
                    with conn.transaction():
                        conn.execute(query)

    def test_server_configuration_change_denied(self):
        with self.llm() as conn:
            conn.execute('SET default_transaction_read_only=off')
            with self.assertRaises(psycopg.errors.InsufficientPrivilege):
                conn.execute("ALTER SYSTEM SET work_mem='4MB'")

    def test_wrong_password_and_other_database_rejected(self):
        with self.assertRaises(psycopg.OperationalError) as wrong_password:
            psycopg.connect(user='llm_triage', password='deliberately-wrong', connect_timeout=3)
        self.assertIn('password authentication failed', str(wrong_password.exception))
        with self.assertRaises(psycopg.OperationalError) as wrong_database:
            psycopg.connect(dbname='postgres', user='llm_triage', password=os.environ['POSTGRES_LLM_PASSWORD'], connect_timeout=3)
        self.assertIn('permission denied for database', str(wrong_database.exception))

    def test_application_role_is_not_admin_and_can_read_forum(self):
        with psycopg.connect(user='forum_app', password=os.environ['POSTGRES_APP_PASSWORD'], autocommit=True) as conn:
            self.assertGreaterEqual(conn.execute('SELECT count(*) FROM users').fetchone()[0], 0)
            with self.assertRaises(psycopg.errors.InsufficientPrivilege):
                conn.execute('SELECT rolpassword FROM pg_authid')
            with self.assertRaises(psycopg.errors.InsufficientPrivilege):
                conn.execute('CREATE TABLE forum.forbidden(id integer)')


if __name__ == '__main__':
    unittest.main()
