import os
import secrets
import sqlite3
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path

from .security import hash_password

DEFAULT_DB = Path(__file__).resolve().parents[1] / "data" / "eventline.sqlite3"
MAX_SEATS = 1_000_000_000
MAX_PRICE_CENTS = 100_000_000

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('user', 'admin'))
);

CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY,
    code TEXT NOT NULL UNIQUE COLLATE NOCASE,
    name TEXT NOT NULL,
    venue TEXT NOT NULL,
    category TEXT NOT NULL,
    starts_at TEXT NOT NULL,
    price_cents INTEGER NOT NULL CHECK (price_cents >= 0),
    seats_available INTEGER NOT NULL CHECK (seats_available >= 0),
    deleted_at TEXT
);

CREATE TABLE IF NOT EXISTS bookings (
    id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id),
    event_id INTEGER NOT NULL REFERENCES events(id),
    tickets INTEGER NOT NULL CHECK (tickets > 0),
    total_price_cents INTEGER NOT NULL CHECK (total_price_cents >= 0),
    booked_at TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('confirmed', 'cancelled'))
);

CREATE INDEX IF NOT EXISTS upcoming_events ON events(starts_at) WHERE deleted_at IS NULL;
CREATE INDEX IF NOT EXISTS user_bookings ON bookings(user_id, id DESC);
CREATE INDEX IF NOT EXISTS event_bookings ON bookings(event_id, status);
"""


def db_path():
    return Path(os.environ.get("EVENTLINE_DB", DEFAULT_DB)).expanduser().resolve()


def now_utc():
    return datetime.now(UTC).isoformat(timespec="microseconds")


@contextmanager
def connection(path, *, write=False):
    db = sqlite3.connect(path, timeout=10, isolation_level=None)
    db.row_factory = sqlite3.Row
    try:
        db.execute("PRAGMA foreign_keys = ON")
        if write:
            # Acquire the writer lock before reading any booking or inventory state.
            db.execute("BEGIN IMMEDIATE")
        yield db
        if write:
            db.commit()
    except BaseException:
        if db.in_transaction:
            db.rollback()
        raise
    finally:
        db.close()


def init_db(path):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with connection(path) as db:
        db.execute("PRAGMA journal_mode = WAL")
        db.executescript(SCHEMA)


def load_secret(path):
    configured = os.environ.get("EVENTLINE_SECRET")
    if configured is not None:
        if len(configured.encode()) < 32:
            raise ValueError("EVENTLINE_SECRET must be at least 32 bytes.")
        return configured
    secret_path = Path(path).with_suffix(".secret")
    # Serialize first-run initialization across local server processes.
    with connection(path, write=True):
        if not secret_path.exists():
            fd = os.open(secret_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, "w") as file:
                file.write(secrets.token_urlsafe(48))
        return secret_path.read_text().strip()


def create_admin(path, email, password, name="Eventline Admin"):
    password_hash = hash_password(password)
    with connection(path, write=True) as db:
        db.execute(
            "INSERT INTO users(name, email, password_hash, role) VALUES (?, ?, ?, 'admin')",
            (name, email.strip().lower(), password_hash),
        )
