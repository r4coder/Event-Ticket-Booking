import io
import os
import sqlite3
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from backend.cli import main
from backend.services import list_events
from backend.storage import connection, init_db, load_secret


class SetupTools(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.db = Path(directory.name) / "db.sqlite3"

    def run_cli(self, *args, password="TestAdminPassword01"):
        with (
            patch.dict(os.environ, {"EVENTLINE_DB": str(self.db), "EVENTLINE_ADMIN_PASSWORD": password}),
            patch("sys.argv", ["backend.cli", *args]),
            redirect_stdout(io.StringIO()),
            redirect_stderr(io.StringIO()),
        ):
            main()

    def test_seed_is_repeatable(self):
        self.run_cli("seed")
        events = list_events(self.db)
        self.assertEqual(len(events), 4)
        self.assertTrue(any(event["seats_available"] == 0 for event in events))
        self.run_cli("seed")
        self.assertEqual(list_events(self.db), events)

    def test_create_admin_validates_and_rejects_duplicates(self):
        self.run_cli("create-admin", "--email", "Admin@example.com")
        with connection(self.db) as db:
            admin = db.execute("SELECT email, role, password_hash FROM users").fetchone()
        self.assertEqual(admin["email"], "admin@example.com")
        self.assertEqual(admin["role"], "admin")
        self.assertNotIn("TestAdminPassword01", admin["password_hash"])
        with self.assertRaises(SystemExit):
            self.run_cli("create-admin", "--email", "admin@example.com")
        with self.assertRaises(SystemExit):
            self.run_cli("create-admin", "--email", "invalid", password="too short")

    def test_generated_secret_persists_and_validates_a_configured_key(self):
        init_db(self.db)
        with patch.dict(os.environ, clear=True):
            first = load_secret(self.db)
            self.assertGreaterEqual(len(first), 32)
            self.assertEqual(load_secret(self.db), first)
        with patch.dict(os.environ, {"EVENTLINE_SECRET": "short"}):
            with self.assertRaises(ValueError):
                load_secret(self.db)
        with patch.dict(os.environ, {"EVENTLINE_SECRET": "configured-secret" * 3}):
            self.assertEqual(load_secret(self.db), "configured-secret" * 3)

    def test_foreign_key_failure_rolls_back_a_write(self):
        init_db(self.db)
        with self.assertRaises(sqlite3.IntegrityError):
            with connection(self.db, write=True) as db:
                db.execute("INSERT INTO users VALUES (1, 'Test', 'test@example.com', 'hash', 'user')")
                db.execute("INSERT INTO bookings VALUES (1, 1, 999, 1, 0, 'now', 'confirmed')")
        with connection(self.db) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM users").fetchone()[0], 0)
