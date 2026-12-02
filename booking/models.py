from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time
from decimal import Decimal
from enum import Enum


class ReservationStatus(str, Enum):
    CONFIRMED = "已确认"
    CANCELLED = "已取消"


@dataclass(frozen=True)
class User:
    user_id: str
    name: str
    phone: str
    password: str
    is_member: bool = False


@dataclass(frozen=True)
class Venue:
    venue_id: str
    name: str
    venue_type: str
    area: str
    hourly_rate: Decimal
    capacity: int
    open_time: time
    close_time: time
    description: str


@dataclass
class Reservation:
    reservation_id: str
    venue_id: str
    user_id: str
    booking_date: date
    start_time: time
    end_time: time
    party_size: int
    notes: str
    total_price: Decimal
    status: ReservationStatus = ReservationStatus.CONFIRMED
    refund_amount: Decimal = Decimal("0.00")
    created_at: datetime | None = None

    @property
    def start_at(self) -> datetime:
        return datetime.combine(self.booking_date, self.start_time)

    @property
    def end_at(self) -> datetime:
        return datetime.combine(self.booking_date, self.end_time)

