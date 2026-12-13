import sqlite3
from contextlib import asynccontextmanager
from datetime import datetime, time
from decimal import Decimal
from pathlib import Path
from typing import Annotated

import jwt
from fastapi import Depends, FastAPI, HTTPException, Path as PathParam, Query
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from fastapi.staticfiles import StaticFiles

from . import services
from .schemas import AddSeats, BookTickets, EventCreate, EventUpdate, Login, Register, normalize_datetime
from .security import hash_password, issue_token, read_token, verify_password
from .storage import MAX_PRICE_CENTS, connection, db_path, init_db, load_secret

FRONTEND = Path(__file__).resolve().parents[1] / "frontend" / "dist"
EntityId = Annotated[int, PathParam(gt=0, le=2**63 - 1)]
FilterText = Annotated[str | None, Query(max_length=120)]
FilterPrice = Annotated[Decimal | None, Query(ge=0, le=Decimal(MAX_PRICE_CENTS) / 100, decimal_places=2)]


def date_bound(value, *, end=False):
    if not value:
        return None
    try:
        if len(value) == 10:
            value = datetime.combine(datetime.strptime(value, "%Y-%m-%d").date(),
                                     time.max if end else time.min)
        else:
            value = datetime.fromisoformat(value)
        return normalize_datetime(value).isoformat(timespec="microseconds")
    except (ValueError, OverflowError) as error:
        raise HTTPException(422, "Use an ISO date or date-time for date filters.") from error


def create_app(path=None, secret=None):
    path = Path(path) if path is not None else db_path()

    @asynccontextmanager
    async def lifespan(app):
        init_db(path)
        app.state.secret = secret or load_secret(path)
        app.state.dummy_hash = hash_password("unused-account-password")
        yield

    app = FastAPI(title="Eventline API", version="1.0.0", lifespan=lifespan)
    bearer = HTTPBearer(auto_error=False)

    def current_user(credentials: HTTPAuthorizationCredentials | None = Depends(bearer)):
        unauthorized = HTTPException(401, "Please sign in to continue.", headers={"WWW-Authenticate": "Bearer"})
        if credentials is None:
            raise unauthorized
        try:
            user_id = read_token(credentials.credentials, app.state.secret)
            if not 0 < user_id <= 2**63 - 1:
                raise unauthorized
        except (jwt.InvalidTokenError, ValueError) as error:
            raise unauthorized from error
        with connection(path) as db:
            user = db.execute("SELECT id, name, email, role FROM users WHERE id = ?", (user_id,)).fetchone()
        if user is None:
            raise unauthorized
        return dict(user)

    def check_admin(user):
        if user["role"] != "admin":
            raise HTTPException(403, "Administrator access is required.")

    def admin_user(user=Depends(current_user)):
        check_admin(user)
        return user

    def session(user):
        return {"access_token": issue_token(user["id"], app.state.secret),
                "token_type": "bearer", "user": user}

    @app.get("/api/health")
    def health():
        return {"status": "ok"}

    @app.post("/api/auth/register", status_code=201)
    def register(form: Register):
        password_hash = hash_password(form.password)
        with connection(path, write=True) as db:
            try:
                result = db.execute(
                    "INSERT INTO users(name, email, password_hash, role) VALUES (?, ?, ?, 'user')",
                    (form.name, form.email, password_hash),
                )
            except sqlite3.IntegrityError as error:
                if error.sqlite_errorcode != sqlite3.SQLITE_CONSTRAINT_UNIQUE:
                    raise
                raise HTTPException(409, "An account with this email already exists.") from error
        return session({"id": result.lastrowid, "name": form.name, "email": form.email, "role": "user"})

    @app.post("/api/auth/login")
    def login(form: Login):
        with connection(path) as db:
            user = db.execute("SELECT * FROM users WHERE email = ?", (form.email,)).fetchone()
        account_hash = user["password_hash"] if user else app.state.dummy_hash
        if not verify_password(form.password, account_hash) or user is None:
            raise HTTPException(401, "Email or password is incorrect.")
        public_user = dict(user)
        del public_user["password_hash"]
        return session(public_user)

    @app.get("/api/events")
    def upcoming(include_past: bool = False, user=Depends(current_user)):
        if include_past:
            check_admin(user)
        return services.list_events(path, include_past=include_past)

    @app.get("/api/events/search")
    def search(
        q: FilterText = None,
        name: FilterText = None,
        venue: FilterText = None,
        category: FilterText = None,
        date_from: Annotated[str | None, Query(max_length=40)] = None,
        date_to: Annotated[str | None, Query(max_length=40)] = None,
        min_price: FilterPrice = None,
        max_price: FilterPrice = None,
        user=Depends(current_user),
    ):
        start = date_bound(date_from)
        end = date_bound(date_to, end=True)
        if start and end and start > end:
            raise HTTPException(422, "The start date must be on or before the end date.")
        if min_price is not None and max_price is not None and min_price > max_price:
            raise HTTPException(422, "The minimum price must be at or below the maximum price.")
        filters = [
            ("instr(lower(name || ' ' || venue || ' ' || category), lower(?)) > 0", q),
            ("instr(lower(name), lower(?)) > 0", name),
            ("instr(lower(venue), lower(?)) > 0", venue),
            ("lower(category) = lower(?)", category),
            ("starts_at >= ?", start),
            ("starts_at <= ?", end),
            ("price_cents >= ?", int(min_price * 100) if min_price is not None else None),
            ("price_cents <= ?", int(max_price * 100) if max_price is not None else None),
        ]
        return services.list_events(path, filters=filters)

    @app.post("/api/events", status_code=201)
    def add_event(form: EventCreate, admin=Depends(admin_user)):
        return services.create_event(path, form)

    @app.put("/api/events/{event_id}")
    def update_event(event_id: EntityId, form: EventUpdate, admin=Depends(admin_user)):
        return services.update_event(path, event_id, form)

    @app.delete("/api/events/{event_id}", status_code=204)
    def delete_event(event_id: EntityId, admin=Depends(admin_user)):
        services.delete_event(path, event_id)

    @app.post("/api/events/{event_id}/add-seats")
    def add_seats(event_id: EntityId, form: AddSeats, admin=Depends(admin_user)):
        return services.add_seats(path, event_id, form.seats)

    @app.post("/api/events/{event_id}/book", status_code=201)
    def book(event_id: EntityId, form: BookTickets, user=Depends(current_user)):
        return services.book_tickets(path, user["id"], event_id, form.tickets)

    @app.get("/api/bookings/me")
    def my_bookings(user=Depends(current_user)):
        return services.user_bookings(path, user["id"])

    @app.post("/api/bookings/{booking_id}/cancel")
    def cancel(booking_id: EntityId, user=Depends(current_user)):
        return services.cancel_booking(path, user["id"], booking_id)

    if FRONTEND.is_dir():
        # Register this after all API routes so the build can share the API's origin.
        app.mount("/", StaticFiles(directory=FRONTEND, html=True), name="web")

    return app


app = create_app()
