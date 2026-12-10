"""Ordinary application flows and persistence; no exploit payloads."""
import importlib
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import database
from werkzeug.test import Client
from werkzeug.wrappers import Response


class RuntimeTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.original_path = database.DB_NAME
        database.DB_NAME = str(Path(self.directory.name) / "nested" / "test.db")
        self.addCleanup(setattr, database, "DB_NAME", self.original_path)
        database.create_db()
        self.application = importlib.import_module("app").app
        # Exercise WSGI directly: Flask 2.0.1's test client uses Werkzeug's
        # removed as_tuple test API, while the actual HTTP app does not.
        self.client = Client(self.application, Response)

    def test_first_boot_seeds_both_tables(self):
        with sqlite3.connect(database.DB_NAME) as conn:
            self.assertEqual(conn.execute("SELECT count(*) FROM users").fetchone()[0], 3)
            self.assertEqual(conn.execute("SELECT count(*) FROM messages").fetchone()[0], 3)
        self.assertEqual(self.client.get("/healthz").data, b"ok\n")

    def test_repeated_init_preserves_changes_and_deletions(self):
        with sqlite3.connect(database.DB_NAME) as conn:
            conn.execute("DELETE FROM messages")
            conn.execute("DELETE FROM users WHERE username = 'qwer'")
            conn.execute("UPDATE users SET password = 'changed' WHERE username = 'user1'")
        database.create_db()
        database.create_db()
        with sqlite3.connect(database.DB_NAME) as conn:
            self.assertEqual(conn.execute("SELECT count(*) FROM messages").fetchone()[0], 0)
            self.assertEqual(conn.execute("SELECT count(*) FROM users").fetchone()[0], 2)
            self.assertEqual(conn.execute("SELECT password FROM users WHERE username = 'user1'").fetchone()[0], "changed")

    def test_existing_users_database_gains_messages_table(self):
        with sqlite3.connect(database.DB_NAME) as conn:
            conn.execute("DROP TABLE messages")
        database.create_db()
        self.assertEqual(self.client.get("/healthz").status_code, 200)
        with sqlite3.connect(database.DB_NAME) as conn:
            self.assertEqual(conn.execute("SELECT count(*) FROM messages").fetchone()[0], 0)

    def test_healthcheck_detects_missing_table(self):
        with sqlite3.connect(database.DB_NAME) as conn:
            conn.execute("DROP TABLE users")
        response = self.client.get("/healthz")
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.data, b"unhealthy\n")

    def test_unwritable_database_path_fails_initialization(self):
        database.DB_NAME = self.directory.name  # A directory is not a DB file.
        with self.assertRaises(sqlite3.OperationalError):
            database.create_db()

    def test_registration_login_and_forum(self):
        response = self.client.post("/register", data={"username": "smoke-user", "password": "smoke-pass"})
        self.assertEqual(response.status_code, 302)
        response = self.client.post("/login", data={"username": "smoke-user", "password": "smoke-pass"})
        self.assertEqual(response.status_code, 302)
        response = self.client.post("/forum", data={"content": "Ordinary smoke test message"})
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Ordinary smoke test message", response.data)
        for path in ("/search?q=smoke-user", "/profile/smoke-user", "/static/style.css", "/ping", "/ssrf"):
            with self.subTest(path=path):
                response = self.client.get(path)
                self.assertEqual(response.status_code, 200)
                response.close()
        self.assertEqual(self.client.get("/admin").status_code, 403)
        self.client.get("/logout")
        self.assertEqual(self.client.get("/forum").status_code, 302)

    @unittest.skipUnless(sys.platform.startswith("linux"), "Requires Linux iputils-ping")
    def test_linux_ping_loopback_as_container_user(self):
        self.client.post("/login", data={"username": "user1", "password": "pass123"})
        response = self.client.post("/ping", data={"host": "127.0.0.1"})
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"4 packets transmitted, 4 received", response.data)
        response = self.client.post("/ping", data={"host": "not-an-ip"})
        self.assertEqual(response.status_code, 200)
        self.assertIn("Введите корректный IP-адрес".encode(), response.data)

    def test_triage_inputs_do_not_include_expected_answers(self):
        response = self.client.get('/triage/cases.json')
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertTrue(data['synthetic'])
        self.assertEqual(data['cve'], 'CVE-2021-44228')
        self.assertEqual([case['id'] for case in data['cases']], ['TR-101', 'TR-102', 'TR-103'])
        for case in data['cases']:
            self.assertNotIn('verdict', case)
            self.assertNotIn('reason', case)
            self.assertTrue(case['evidence'])
        self.assertNotIn('REFERENCE', response.get_data(as_text=True))

    def test_triage_scoring_and_invalid_submission(self):
        for path in ('/triage', '/triage/reference'):
            self.assertEqual(self.client.get(path).status_code, 200)
        answers = {'TR-101': 'not_affected', 'TR-102': 'needs_information', 'TR-103': 'affected'}
        response = self.client.post('/triage', data=answers)
        self.assertIn('Результат: 3 / 3'.encode(), response.data)
        answers['TR-101'] = 'affected'
        response = self.client.post('/triage', data=answers)
        self.assertIn('Результат: 2 / 3'.encode(), response.data)
        response = self.client.post('/triage', data={'TR-101': 'unknown'})
        self.assertEqual(response.status_code, 400)
        self.assertIn('Выберите вердикт'.encode(), response.data)


if __name__ == "__main__":
    unittest.main()
