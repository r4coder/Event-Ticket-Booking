from datetime import UTC, datetime
from typing import Annotated

from pydantic import AfterValidator, BaseModel, Field, StringConstraints, field_validator, model_validator

from .storage import MAX_PRICE_CENTS, MAX_SEATS

ShortText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
Code = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=32,
                                        pattern=r"^[A-Za-z0-9_-]+$")]
Email = Annotated[str, StringConstraints(strip_whitespace=True, to_lower=True, max_length=254,
                                         pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")]
Price = Annotated[int, Field(strict=True, ge=0, le=MAX_PRICE_CENTS)]
Seats = Annotated[int, Field(strict=True, ge=0, le=MAX_SEATS)]
PositiveSeats = Annotated[int, Field(strict=True, ge=1, le=MAX_SEATS)]


def normalize_datetime(value):
    if value.tzinfo is None:
        value = value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


EventTime = Annotated[datetime, AfterValidator(normalize_datetime)]


class Login(BaseModel):
    email: Email
    password: str = Field(min_length=1, max_length=128)


class Register(Login):
    name: ShortText
    password: str = Field(min_length=8, max_length=128)


class EventFields(BaseModel):
    @field_validator("code", check_fields=False)
    @classmethod
    def uppercase_code(cls, value):
        return value.upper() if value else value


class EventCreate(EventFields):
    code: Code
    name: ShortText
    venue: ShortText
    category: ShortText
    starts_at: EventTime
    price_cents: Price
    seats_available: Seats


class EventUpdate(EventFields):
    code: Code | None = None
    name: ShortText | None = None
    venue: ShortText | None = None
    category: ShortText | None = None
    starts_at: EventTime | None = None
    price_cents: Price | None = None
    seats_available: Seats | None = None

    @model_validator(mode="after")
    def require_changes(self):
        if not self.model_fields_set or any(getattr(self, field) is None for field in self.model_fields_set):
            raise ValueError("Supply at least one event field. Event fields cannot be null.")
        return self


class BookTickets(BaseModel):
    tickets: PositiveSeats


class AddSeats(BaseModel):
    seats: PositiveSeats
