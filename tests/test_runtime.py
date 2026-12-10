"""Integration tests use a disposable PostgreSQL database, never live forum data."""
import importlib
import os
from pathlib import Path
import sys
import unittest
import uuid

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import database
import psycopg
from psycopg import sql
from werkzeug.test import Client
from werkzeug.wrappers import Response


class RuntimeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.original_database = os.environ.get('PGDATABASE')
        cls.original_options = os.environ.get('PGOPTIONS')
        cls.test_database = 'forum_test_' + uuid.uuid4().hex
        with database.connect(dbname='postgres') as conn:
            conn.execute(sql.SQL('CREATE DATABASE {}').format(sql.Identifier(cls.test_database)))
        os.environ['PGDATABASE'] = cls.test_database
        os.environ['PGOPTIONS'] = '-c search_path=forum,pg_catalog'

    @classmethod
    def tearDownClass(cls):
        with database.connect(dbname='postgres') as conn:
            conn.execute(sql.SQL('DROP DATABASE {} WITH (FORCE)').format(sql.Identifier(cls.test_database)))
        for key, value in (('PGDATABASE', cls.original_database), ('PGOPTIONS', cls.original_options)):
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value

    def setUp(self):
        with database.connect() as conn, conn.transaction():
            conn.execute('DROP SCHEMA IF EXISTS forum CASCADE')
            conn.execute('DROP SCHEMA IF EXISTS inventory CASCADE')
            database.create_tables(conn)
            database.initialize_data(conn)
        self.application = importlib.import_module('app').app
        self.client = Client(self.application, Response)

    def test_seed_and_repeated_initialization_preserve_progress(self):
        with database.connect() as conn:
            self.assertEqual(conn.execute('SELECT count(*) AS n FROM users').fetchone()['n'], 3)
            conn.execute('DELETE FROM messages')
            conn.execute("DELETE FROM users WHERE username='qwer'")
            conn.execute("UPDATE users SET password='changed' WHERE username='user1'")
            with conn.transaction():
                database.create_tables(conn)
                database.initialize_data(conn)
            self.assertEqual(conn.execute('SELECT count(*) AS n FROM messages').fetchone()['n'], 0)
            self.assertEqual(conn.execute('SELECT count(*) AS n FROM users').fetchone()['n'], 2)
            self.assertEqual(conn.execute("SELECT password FROM users WHERE username='user1'").fetchone()['password'], 'changed')

    def test_healthcheck_detects_missing_table(self):
        self.assertEqual(self.client.get('/healthz').data, b'ok\n')
        with database.connect() as conn:
            conn.execute('DROP TABLE messages')
        self.assertEqual(self.client.get('/healthz').status_code, 503)

    def test_registration_login_search_profile_and_forum(self):
        username = "O'Reilly"
        self.assertEqual(self.client.post('/register', data={'username': username, 'password': 'test-pass'}).status_code, 302)
        duplicate = self.client.post('/register', data={'username': username, 'password': 'test-pass'})
        self.assertEqual(duplicate.status_code, 200)
        self.assertEqual(self.client.post('/login', data={'username': username, 'password': 'test-pass'}).status_code, 302)
        response = self.client.post('/forum', data={'content': 'PostgreSQL ordinary message'})
        self.assertIn(b'PostgreSQL ordinary message', response.data)
        for route in ("/search?q=O%27Reilly", "/profile/O%27Reilly", '/static/style.css', '/ping', '/ssrf'):
            with self.subTest(route=route):
                response = self.client.get(route)
                self.assertEqual(response.status_code, 200)
                if route.startswith('/profile'):
                    self.assertNotIn(b'Undefined', response.data)
                response.close()
        self.assertEqual(self.client.get('/admin').status_code, 403)
        self.client.get('/logout')
        self.assertEqual(self.client.get('/forum').status_code, 302)

    def test_admin_and_message_delete(self):
        self.client.post('/login', data={'username': 'admin', 'password': 'admin123'})
        self.assertEqual(self.client.get('/admin').status_code, 200)
        with database.connect() as conn:
            message = conn.execute("INSERT INTO messages(user_id,content) VALUES (1,'delete me') RETURNING id").fetchone()['id']
        self.assertEqual(self.client.post(f'/delete_message/{message}').status_code, 200)
        with database.connect() as conn:
            self.assertIsNone(conn.execute('SELECT 1 FROM messages WHERE id=%s', (message,)).fetchone())

    @unittest.skipUnless(sys.platform.startswith('linux'), 'Requires Linux ping')
    def test_linux_ping(self):
        self.client.post('/login', data={'username': 'user1', 'password': 'pass123'})
        response = self.client.post('/ping', data={'host': '127.0.0.1'})
        self.assertIn(b'4 packets transmitted, 4 received', response.data)



if __name__ == '__main__':
    unittest.main()
