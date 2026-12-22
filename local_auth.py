import re
import sqlite3
from contextlib import contextmanager
from pathlib import Path

import bcrypt


DATABASE_PATH = Path(__file__).resolve().parent / "users.db"
USERNAME_PATTERN = re.compile(r"^[a-z0-9_.-]{3,32}$")
MAX_PASSWORD_BYTES = 72


@contextmanager
def _database():
    connection = sqlite3.connect(DATABASE_PATH)
    try:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                username TEXT PRIMARY KEY,
                password_hash BLOB NOT NULL
            )
            """
        )
        DATABASE_PATH.chmod(0o600)
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def _normalize_username(username: str) -> str:
    normalized = username.strip().casefold()
    if not USERNAME_PATTERN.fullmatch(normalized):
        raise ValueError("Use 3–32 letters, numbers, dots, underscores, or hyphens.")
    return normalized


def _password_bytes(password: str) -> bytes:
    encoded = password.encode("utf-8")
    if len(encoded) < 8 or len(encoded) > MAX_PASSWORD_BYTES:
        raise ValueError("Password must be 8–72 bytes long.")
    return encoded


def register_user(username: str, password: str) -> None:
    normalized_username = _normalize_username(username)
    password_hash = bcrypt.hashpw(_password_bytes(password), bcrypt.gensalt())

    try:
        with _database() as connection:
            connection.execute(
                "INSERT INTO users (username, password_hash) VALUES (?, ?)",
                (normalized_username, password_hash),
            )
    except sqlite3.IntegrityError as error:
        raise ValueError("That username is already registered.") from error


def authenticate_user(username: str, password: str) -> str | None:
    try:
        normalized_username = _normalize_username(username)
        password_bytes = _password_bytes(password)
    except ValueError:
        return None

    with _database() as connection:
        row = connection.execute(
            "SELECT password_hash FROM users WHERE username = ?",
            (normalized_username,),
        ).fetchone()

    if row is None or not bcrypt.checkpw(password_bytes, row[0]):
        return None
    return normalized_username
