import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from pathlib import Path

from fastapi.testclient import TestClient

from backend.main import create_app
from backend.storage import init_db, create_admin


class BookingAPI(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.db = Path(directory.name) / "test.sqlite3"
        self.start_app()
        create_admin(self.db, "admin@example.com", "TestingAdmin01")
        self.admin = self.login("admin@example.com", "TestingAdmin01")
        self.user = self.register("guest@example.com")
        self.other = self.register("other@example.com")
        self.event = {
            "code": "LIVE-01", "name": "Jazz Night", "venue": "Blue Hall",
            "category": "Concert", "starts_at": self.date(5),
            "price_cents": 1205, "seats_available": 8,
        }

    def start_app(self):
        init_db(self.db)
        client = TestClient(create_app(self.db, "a-test-token-key-long-enough-for-hmac"))
        self.client = client.__enter__()
        self.addCleanup(client.__exit__, None, None, None)

    @staticmethod
    def date(days):
        return (datetime.now(UTC) + timedelta(days=days)).isoformat()

    def call(self, method, path, status=200, headers=None, **kwargs):
        response = self.client.request(method, "/api" + path, headers=headers, **kwargs)
        self.assertEqual(response.status_code, status, response.text)
        return response.json() if response.content else None

    def login(self, email, password):
        data = self.call("POST", "/auth/login", json={"email": email, "password": password})
        return {"Authorization": "Bearer " + data["access_token"]}

    def register(self, email):
        data = self.call("POST", "/auth/register", 201, json={
            "name": "Test Guest", "email": email, "password": "TestingGuest01", "role": "admin",
        })
        self.assertEqual(data["user"]["role"], "user")
        return {"Authorization": "Bearer " + data["access_token"]}

    def create_event(self, **changes):
        return self.call("POST", "/events", 201, self.admin, json=self.event | changes)

    def book(self, event, tickets, status=201, headers=None):
        return self.call("POST", f"/events/{event['id']}/book", status, headers or self.user,
                         json={"tickets": tickets})

    def available(self):
        return self.call("GET", "/events", headers=self.user)[0]["seats_available"]

    def test_authentication_and_roles(self):
        self.call("GET", "/events", 401)
        self.call("GET", "/events", 401, {"Authorization": "Bearer invalid"})
        self.call("POST", "/events", 403, self.user, json=self.event)
        event = self.create_event()
        for method, suffix, data in [("PUT", "", {"name": "Changed"}),
                                     ("DELETE", "", None),
                                     ("POST", "/add-seats", {"seats": 5})]:
            self.call(method, f"/events/{event['id']}{suffix}", 403, self.user, json=data)
        self.call("POST", "/auth/login", 401, json={
            "email": "guest@example.com", "password": "wrong password",
        })
        self.call("POST", "/auth/register", 409, json={
            "email": "GUEST@example.com", "password": "NewPassword01", "name": "Guest",
        })

    def test_unique_codes_update_and_delete(self):
        first = self.create_event()
        self.call("POST", "/events", 409, self.admin, json=self.event | {"code": "live-01"})
        second = self.create_event(code="LIVE-02")
        self.call("PUT", f"/events/{second['id']}", 409, self.admin, json={"code": "LIVE-01"})
        edited = self.call("PUT", f"/events/{first['id']}", headers=self.admin,
                           json={"name": "Jazz Morning", "code": "LIVE-AM"})
        self.assertEqual(edited["name"], "Jazz Morning")
        self.call("DELETE", f"/events/{second['id']}", 204, self.admin)
        self.call("DELETE", f"/events/{second['id']}", 404, self.admin)

    def test_validated_search_and_upcoming(self):
        expected = self.create_event()
        self.create_event(code="OTHER", name="Design Summit", venue="Blue Hall",
                          category="Conference", price_cents=9900, starts_at=self.date(10))
        self.create_event(code="PAST", starts_at=self.date(-1))
        self.assertEqual(len(self.call("GET", "/events", headers=self.user)), 2)
        for query in [
            {"name": "jAzZ"}, {"venue": "Blue", "category": "Concert"},
            {"date_from": self.date(4), "date_to": self.date(6)},
            {"min_price": "10.00", "max_price": "12.05"},
            {"q": "night", "category": "concert", "venue": "Hall"},
        ]:
            matches = self.call("GET", "/events/search", headers=self.user, params=query)
            self.assertEqual([event["id"] for event in matches], [expected["id"]])
        for query in [{"min_price": "50", "max_price": "5"}, {"min_price": "-1"},
                      {"date_from": self.date(6), "date_to": self.date(4)},
                      {"date_from": "invalid"}]:
            self.call("GET", "/events/search", 422, self.user, params=query)

    def test_ticket_validation_and_sold_out(self):
        event = self.create_event()
        for tickets in [0, -1, 1.5, "2", True, None]:
            self.book(event, tickets, 422)
            self.assertEqual(self.available(), 8)
        self.book(event, 9, 409)
        self.assertEqual(self.available(), 8)
        self.book(event, 8)
        self.book(event, 1, 409)
        self.assertEqual(self.available(), 0)
        self.assertEqual(len(self.call("GET", "/bookings/me", headers=self.user)), 1)

    def test_price_history_and_database_persistence(self):
        event = self.create_event()
        booked = self.book(event, 3)
        self.assertEqual(booked["total_price_cents"], 3615)
        self.assertEqual(booked["status"], "confirmed")
        self.assertEqual(booked["event_id"], event["id"])
        self.assertEqual(booked["tickets"], 3)
        datetime.fromisoformat(booked["booked_at"])
        self.call("PUT", f"/events/{event['id']}", headers=self.admin, json={"price_cents": 2000})
        self.start_app()
        [saved] = self.call("GET", "/bookings/me", headers=self.user)
        self.assertEqual(saved["total_price_cents"], 3615)
        self.assertEqual(self.available(), 5)
        self.assertEqual(self.call("GET", "/bookings/me", headers=self.other), [])

    def test_cancellation_ownership_and_idempotence(self):
        event = self.create_event()
        booked = self.book(event, 3)
        path = f"/bookings/{booked['id']}/cancel"
        self.call("POST", path, 403, self.other)
        self.call("POST", path, 403, self.admin)
        self.assertEqual(self.available(), 5)
        self.assertEqual(self.call("POST", path, headers=self.user)["status"], "cancelled")
        self.call("POST", path, 409, self.user)
        self.assertEqual(self.available(), 8)

    def test_past_event_cannot_be_booked_or_cancelled(self):
        event = self.create_event()
        booked = self.book(event, 3)
        self.call("PUT", f"/events/{event['id']}", headers=self.admin,
                  json={"starts_at": self.date(-1)})
        self.book(event, 1, 409)
        self.call("POST", f"/bookings/{booked['id']}/cancel", 409, self.user)
        [saved] = self.call("GET", "/bookings/me", headers=self.user)
        self.assertEqual(saved["status"], "confirmed")

    def test_add_seats_and_keep_booking_after_event_removal(self):
        event = self.create_event(seats_available=0)
        path = f"/events/{event['id']}/add-seats"
        self.call("POST", path, 422, self.admin, json={"seats": 0})
        self.assertEqual(self.available(), 0)
        self.call("POST", path, headers=self.admin, json={"seats": 5})
        booked = self.book(event, 2)
        self.call("DELETE", f"/events/{event['id']}", 409, self.admin)
        self.call("POST", f"/bookings/{booked['id']}/cancel", headers=self.user)
        self.call("DELETE", f"/events/{event['id']}", 204, self.admin)
        [saved] = self.call("GET", "/bookings/me", headers=self.user)
        self.assertEqual(saved["event_name"], event["name"])
        self.book(event, 1, 404)

    def test_concurrent_sales_do_not_oversell(self):
        event = self.create_event(seats_available=3)
        path = f"/api/events/{event['id']}/book"
        with ThreadPoolExecutor(max_workers=2) as workers:
            codes = list(workers.map(lambda headers: self.client.post(
                path, headers=headers, json={"tickets": 3}).status_code, [self.user, self.other]))
        self.assertEqual(sorted(codes), [201, 409])
        self.assertEqual(self.available(), 0)

    def test_concurrent_cancellation_returns_seats_once(self):
        event = self.create_event()
        booked = self.book(event, 3)
        path = f"/api/bookings/{booked['id']}/cancel"
        with ThreadPoolExecutor(max_workers=2) as workers:
            codes = list(workers.map(lambda _: self.client.post(
                path, headers=self.user).status_code, range(2)))
        self.assertEqual(sorted(codes), [200, 409])
        self.assertEqual(self.available(), 8)

    def test_admin_query_includes_past_and_detects_missing_events(self):
        self.call("GET", "/health")
        self.create_event(code="PAST", starts_at=self.date(-1))
        self.call("GET", "/events?include_past=true", 403, self.user)
        [event] = self.call("GET", "/events?include_past=true", headers=self.admin)
        self.assertEqual(event["code"], "PAST")
        self.call("PUT", "/events/9999", 404, self.admin, json={"name": "Missing"})
        self.call("POST", "/events/9999/add-seats", 404, self.admin, json={"seats": 5})
        self.call("POST", "/bookings/9999/cancel", 404, self.user)

    def test_event_fields_and_inventory_limits(self):
        event = self.create_event(starts_at=self.date(5).split("+", 1)[0])
        self.assertTrue(event["starts_at"].endswith("+00:00"))
        self.call("POST", "/events", 422, self.admin, json=self.event | {"price_cents": 1.5})
        self.call("PUT", f"/events/{event['id']}", 422, self.admin, json={"name": None})
        self.call("PUT", f"/events/{event['id']}", 422, self.admin, json={})
        self.book(event, 1)
        self.call("PUT", f"/events/{event['id']}", 409, self.admin,
                  json={"seats_available": 1_000_000_000})
        self.call("POST", f"/events/{event['id']}/add-seats", 409, self.admin,
                  json={"seats": 1_000_000_000})
        self.assertEqual(self.available(), 7)

    def test_date_only_filters_include_the_whole_day(self):
        event = self.create_event()
        day = event["starts_at"][:10]
        [found] = self.call("GET", "/events/search", headers=self.user,
                            params={"date_from": day, "date_to": day})
        self.assertEqual(found["id"], event["id"])
