import argparse
import getpass
import os
import sqlite3
from datetime import UTC, datetime, time, timedelta

from pydantic import ValidationError

from .schemas import Register
from .storage import connection, create_admin, db_path, init_db

DEMO_EVENTS = [
    ("AFTER-HOURS", "After Hours Live", "The Meridian, Mumbai", "Concert", 7, 19, 149900, 120),
    ("DESIGN-WEEK", "Design Week Summit", "Studio 9, Bengaluru", "Conference", 12, 10, 249900, 80),
    ("COURTSIDE", "Courtside Clash", "City Arena, Hyderabad", "Sports", 17, 16, 89900, 36),
    ("LATE-SHOW", "The Late Show", "Black Box Theatre, Pune", "Theatre", 22, 19, 69900, 0),
]


def seed_demo(path):
    today = datetime.now(UTC).date()
    rows = []
    for code, name, venue, category, days, hour, price, seats in DEMO_EVENTS:
        start = datetime.combine(today + timedelta(days=days), time(hour - 6, 30), UTC)
        rows.append((code, name, venue, category, start.isoformat(timespec="microseconds"), price, seats))
    with connection(path, write=True) as db:
        db.executemany(
            """INSERT INTO events(code, name, venue, category, starts_at, price_cents, seats_available)
               VALUES (?, ?, ?, ?, ?, ?, ?) ON CONFLICT(code) DO NOTHING""", rows,
        )


def main():
    parser = argparse.ArgumentParser(description="Initialize Eventline demo data or create an administrator.")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("seed", help="Insert four sample events.")
    admin = commands.add_parser("create-admin", help="Create an administrator.")
    admin.add_argument("--email", required=True)
    admin.add_argument("--name", default="Eventline Admin")
    args = parser.parse_args()
    path = db_path()
    init_db(path)
    if args.command == "seed":
        seed_demo(path)
        print("Demo events added. Existing event codes were kept.")
        return
    password = os.environ.get("EVENTLINE_ADMIN_PASSWORD")
    if password is None:
        password = getpass.getpass("New admin password: ")
        if password != getpass.getpass("Confirm password: "):
            parser.error("Passwords do not match.")
    try:
        user = Register(name=args.name, email=args.email, password=password)
        create_admin(path, user.email, user.password, user.name)
    except ValidationError as error:
        parser.error("; ".join(f"{item['loc'][0]}: {item['msg']}" for item in error.errors()))
    except sqlite3.IntegrityError:
        parser.error("An account with this email already exists.")
    print(f"Administrator created: {user.email}")


if __name__ == "__main__":
    main()
