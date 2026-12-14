import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi import HTTPException
from fastapi.security import HTTPBasicCredentials

from app import main


class AdminBootstrapTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = str(Path(self.temp_dir.name) / "bootstrap.db")
        self.patcher_db = patch.object(main, "DB_PATH", self.db_path)
        self.patcher_user = patch.object(main, "ADMIN_USER", "admin")
        self.patcher_db.start()
        self.patcher_user.start()

    def tearDown(self):
        self.patcher_user.stop()
        self.patcher_db.stop()
        self.temp_dir.cleanup()

    def test_new_database_rejects_missing_password(self):
        with patch.object(main, "ADMIN_PASSWORD", ""):
            with self.assertRaisesRegex(RuntimeError, "Secure first-run administrator bootstrap"):
                main.init_db()

    def test_new_database_rejects_legacy_default(self):
        with patch.object(main, "ADMIN_PASSWORD", "admin"):
            with self.assertRaisesRegex(RuntimeError, "Secure first-run administrator bootstrap"):
                main.init_db()

    def test_admin_dependency_fails_closed_without_provisioned_account(self):
        with patch.object(main, "ADMIN_PASSWORD", ""):
            with self.assertRaises(RuntimeError):
                main.init_db()
        credentials = HTTPBasicCredentials(username="admin", password="admin")
        with self.assertRaises(HTTPException) as raised:
            main.admin(credentials)
        self.assertEqual(raised.exception.status_code, 503)

    def test_new_database_rejects_short_password(self):
        with patch.object(main, "ADMIN_PASSWORD", "short-password"):
            with self.assertRaisesRegex(RuntimeError, "at least 16 characters"):
                main.init_db()

    def test_new_database_seeds_strong_password_hash(self):
        password = "correct-horse-battery-staple-2026"
        with patch.object(main, "ADMIN_PASSWORD", password):
            main.init_db()
        with sqlite3.connect(self.db_path) as conn:
            username, encoded = conn.execute(
                "SELECT username,password_hash FROM admin_credentials WHERE id=1"
            ).fetchone()
        self.assertEqual(username, "admin")
        self.assertTrue(main._password_verify(password, encoded))
        self.assertFalse(main._password_verify("admin", encoded))

    def test_existing_database_credentials_survive_missing_env_password(self):
        password = "existing-strong-admin-password"
        with patch.object(main, "ADMIN_PASSWORD", password):
            main.init_db()
        with sqlite3.connect(self.db_path) as conn:
            before = conn.execute(
                "SELECT username,password_hash FROM admin_credentials WHERE id=1"
            ).fetchone()
        with patch.object(main, "ADMIN_PASSWORD", ""):
            main.init_db()
        with sqlite3.connect(self.db_path) as conn:
            after = conn.execute(
                "SELECT username,password_hash FROM admin_credentials WHERE id=1"
            ).fetchone()
        self.assertEqual(before, after)


if __name__ == "__main__":
    unittest.main()
