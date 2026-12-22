import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import local_auth


class LocalAuthTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database_path = Path(self.temp_dir.name) / "users.db"
        self.database_path_patch = patch.object(
            local_auth, "DATABASE_PATH", self.database_path
        )
        self.database_path_patch.start()

    def tearDown(self):
        self.database_path_patch.stop()
        self.temp_dir.cleanup()

    def test_registration_hashes_password_and_authenticates_case_insensitively(self):
        local_auth.register_user("Nexora.User", "correct-horse")

        with sqlite3.connect(self.database_path) as connection:
            password_hash = connection.execute(
                "SELECT password_hash FROM users WHERE username = ?",
                ("nexora.user",),
            ).fetchone()[0]

        self.assertNotEqual(password_hash, b"correct-horse")
        self.assertEqual(
            local_auth.authenticate_user("NEXORA.USER", "correct-horse"),
            "nexora.user",
        )

    def test_wrong_password_and_duplicate_registration_are_rejected(self):
        local_auth.register_user("nexora", "correct-horse")

        self.assertIsNone(local_auth.authenticate_user("nexora", "wrong-password"))
        with self.assertRaisesRegex(ValueError, "already registered"):
            local_auth.register_user("NEXORA", "another-password")


if __name__ == "__main__":
    unittest.main()
