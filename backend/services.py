import sqlite3

from fastapi import HTTPException

from .storage import MAX_SEATS, connection, now_utc

EVENT_COLUMNS = "id, code, name, venue, category, starts_at, price_cents, seats_available"
BOOKING_COLUMNS = """
    b.id, b.user_id, b.event_id, b.tickets, b.total_price_cents, b.booked_at, b.status,
    e.name AS event_name, e.venue, e.category, e.starts_at,
    CASE WHEN e.deleted_at IS NULL THEN 0 ELSE 1 END AS event_deleted
"""
BOOKING_JOIN = "FROM bookings b JOIN events e ON e.id = b.event_id"


def event_fields(model):
    data = model.model_dump(exclude_unset=True)
    if "starts_at" in data:
        data["starts_at"] = data["starts_at"].isoformat(timespec="microseconds")
    return data


def get_event(db, event_id):
    event = db.execute(
        f"SELECT {EVENT_COLUMNS} FROM events WHERE id = ? AND deleted_at IS NULL", (event_id,)
    ).fetchone()
    if event is None:
        raise HTTPException(404, "Event not found.")
    return event


def list_events(path, *, include_past=False, filters=None):
    criteria = ["deleted_at IS NULL"]
    args = []
    if not include_past:
        criteria.append("starts_at > ?")
        args.append(now_utc())
    if filters:
        for predicate, value in filters:
            if value is not None and value != "":
                criteria.append(predicate)
                args.append(value)
    with connection(path) as db:
        records = db.execute(
            f"SELECT {EVENT_COLUMNS} FROM events WHERE {' AND '.join(criteria)} ORDER BY starts_at, id",
            args,
        )
        return [dict(record) for record in records]


def create_event(path, model):
    data = event_fields(model)
    columns = ", ".join(data)
    placeholders = ", ".join("?" for _ in data)
    with connection(path, write=True) as db:
        try:
            result = db.execute(
                f"INSERT INTO events({columns}) VALUES ({placeholders})", tuple(data.values())
            )
        except sqlite3.IntegrityError as error:
            if error.sqlite_errorcode != sqlite3.SQLITE_CONSTRAINT_UNIQUE:
                raise
            raise HTTPException(409, "This event code is already in use.") from error
        return dict(get_event(db, result.lastrowid))


def check_inventory_limit(db, event_id, available):
    reserved = db.execute(
        "SELECT COALESCE(SUM(tickets), 0) FROM bookings WHERE event_id = ? AND status = 'confirmed'",
        (event_id,),
    ).fetchone()[0]
    if available + reserved > MAX_SEATS:
        raise HTTPException(409, "Available and booked seats exceed the inventory limit.")


def update_event(path, event_id, model):
    data = event_fields(model)
    changes = ", ".join(f"{column} = ?" for column in data)
    with connection(path, write=True) as db:
        get_event(db, event_id)
        if "seats_available" in data:
            check_inventory_limit(db, event_id, data["seats_available"])
        try:
            db.execute(f"UPDATE events SET {changes} WHERE id = ?", (*data.values(), event_id))
        except sqlite3.IntegrityError as error:
            if error.sqlite_errorcode != sqlite3.SQLITE_CONSTRAINT_UNIQUE:
                raise
            raise HTTPException(409, "This event code is already in use.") from error
        return dict(get_event(db, event_id))


def delete_event(path, event_id):
    with connection(path, write=True) as db:
        event = get_event(db, event_id)
        now = now_utc()
        if event["starts_at"] > now and db.execute(
            "SELECT 1 FROM bookings WHERE event_id = ? AND status = 'confirmed' LIMIT 1", (event_id,)
        ).fetchone():
            raise HTTPException(409, "An upcoming event with confirmed bookings cannot be deleted.")
        db.execute("UPDATE events SET deleted_at = ? WHERE id = ?", (now, event_id))


def add_seats(path, event_id, seats):
    with connection(path, write=True) as db:
        event = get_event(db, event_id)
        check_inventory_limit(db, event_id, event["seats_available"] + seats)
        db.execute("UPDATE events SET seats_available = seats_available + ? WHERE id = ?", (seats, event_id))
        return dict(get_event(db, event_id))


def get_booking(db, booking_id):
    booking = db.execute(
        f"SELECT {BOOKING_COLUMNS} {BOOKING_JOIN} WHERE b.id = ?", (booking_id,)
    ).fetchone()
    if booking is None:
        raise HTTPException(404, "Booking not found.")
    return dict(booking)


def book_tickets(path, user_id, event_id, count):
    with connection(path, write=True) as db:
        event = get_event(db, event_id)
        now = now_utc()
        if event["starts_at"] <= now:
            raise HTTPException(409, "This event has already started.")
        if event["seats_available"] < count:
            raise HTTPException(409, f"Only {event['seats_available']} tickets are available.")
        db.execute("UPDATE events SET seats_available = seats_available - ? WHERE id = ?", (count, event_id))
        result = db.execute(
            """INSERT INTO bookings(user_id, event_id, tickets, total_price_cents, booked_at, status)
               VALUES (?, ?, ?, ?, ?, 'confirmed')""",
            (user_id, event_id, count, event["price_cents"] * count, now),
        )
        return get_booking(db, result.lastrowid)


def user_bookings(path, user_id):
    with connection(path) as db:
        bookings = db.execute(
            f"SELECT {BOOKING_COLUMNS} {BOOKING_JOIN} WHERE b.user_id = ? ORDER BY b.id DESC", (user_id,)
        )
        return [dict(booking) for booking in bookings]


def cancel_booking(path, user_id, booking_id):
    with connection(path, write=True) as db:
        booking = get_booking(db, booking_id)
        if booking["user_id"] != user_id:
            raise HTTPException(403, "Only the owner can cancel this booking.")
        if booking["status"] == "cancelled":
            raise HTTPException(409, "This booking has already been cancelled.")
        if booking["event_deleted"] or booking["starts_at"] <= now_utc():
            raise HTTPException(409, "This booking cannot be cancelled after the event starts.")
        db.execute("UPDATE bookings SET status = 'cancelled' WHERE id = ?", (booking_id,))
        db.execute("UPDATE events SET seats_available = seats_available + ? WHERE id = ?",
                   (booking["tickets"], booking["event_id"]))
        return get_booking(db, booking_id)
