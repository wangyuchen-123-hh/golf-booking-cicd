from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from booking.models import ReservationStatus
from booking.service import BusinessRuleError


BOOKING_DATE = date(2026, 11, 27)


def test_seeded_venues_can_be_filtered_by_keyword_type_and_case() -> None:
    from booking.service import BookingService

    service = BookingService()
    assert [venue.venue_id for venue in service.list_venues("果岭")] == ["V002"]
    assert [venue.venue_id for venue in service.list_venues("智能", "智能分析")] == ["V003"]
    assert service.list_venues("", "不存在") == []
    assert len(service.list_venues()) == 3


def test_member_reservation_applies_discount_and_confirmed_status(service) -> None:
    reservation = service.create_reservation(
        "V002", "U001", BOOKING_DATE, "10:00", "11:30", 2, "推杆练习"
    )
    assert reservation.reservation_id == "R0001"
    assert reservation.total_price == Decimal("243.00")
    assert reservation.status is ReservationStatus.CONFIRMED
    assert reservation.start_at.hour == 10
    assert reservation.end_at.minute == 30


def test_non_member_reservation_uses_full_price(service) -> None:
    reservation = service.create_reservation("V001", "U002", BOOKING_DATE, "12:00", "14:00")
    assert reservation.total_price == Decimal("240.00")


@pytest.mark.parametrize(
    "phone,password",
    [
        ("13800001111", "Golf123"),
        ("13900002222", "Golf456"),
    ],
)
def test_login_accepts_seeded_users(service, phone: str, password: str) -> None:
    assert service.login(phone, password).phone == phone


@pytest.mark.parametrize(
    "phone,password,expected",
    [
        ("", "Golf123", "请输入手机号和密码"),
        ("13800001111", "", "请输入手机号和密码"),
        ("13800001111", "wrong", "手机号或密码错误"),
        ("19999999999", "Golf123", "手机号或密码错误"),
    ],
)
def test_login_rejects_invalid_credentials(service, phone: str, password: str, expected: str) -> None:
    with pytest.raises(BusinessRuleError, match=expected):
        service.login(phone, password)


def test_reservation_rejects_missing_venue_or_user(service) -> None:
    with pytest.raises(BusinessRuleError, match="场地不存在"):
        service.create_reservation("V999", "U001", BOOKING_DATE, "10:00", "11:00")
    with pytest.raises(BusinessRuleError, match="用户不存在"):
        service.create_reservation("V001", "U999", BOOKING_DATE, "10:00", "11:00")


def test_reservation_rejects_past_and_same_day_past_time(service) -> None:
    with pytest.raises(BusinessRuleError, match="未来时段"):
        service.create_reservation("V001", "U001", date(2026, 11, 24), "10:00", "11:00")
    with pytest.raises(BusinessRuleError, match="未来时段"):
        service.create_reservation("V001", "U001", date(2026, 11, 25), "08:30", "09:30")


@pytest.mark.parametrize("start,end", [("11:00", "10:00"), ("11:00", "11:00")])
def test_reservation_rejects_non_positive_duration(service, start: str, end: str) -> None:
    with pytest.raises(BusinessRuleError, match="结束时间"):
        service.create_reservation("V001", "U001", BOOKING_DATE, start, end)


@pytest.mark.parametrize(
    "start,end,expected",
    [
        ("10:00", "10:15", "不得少于"),
        ("10:00", "10:45", "30 分钟"),
        ("07:30", "08:30", "开放时间"),
        ("21:30", "22:30", "开放时间"),
    ],
)
def test_reservation_rejects_duration_and_opening_hour_violations(
    service, start: str, end: str, expected: str
) -> None:
    with pytest.raises(BusinessRuleError, match=expected):
        service.create_reservation("V001", "U001", BOOKING_DATE, start, end)


@pytest.mark.parametrize("party_size", [0, -1, 5])
def test_reservation_rejects_invalid_party_size(service, party_size: int) -> None:
    expected = "至少" if party_size < 1 else "最多容纳"
    with pytest.raises(BusinessRuleError, match=expected):
        service.create_reservation(
            "V001", "U001", BOOKING_DATE, "10:00", "11:00", party_size
        )


@pytest.mark.parametrize("start,end", [("bad", "11:00"), ("10:00", "bad")])
def test_reservation_rejects_bad_time_format(service, start: str, end: str) -> None:
    with pytest.raises(BusinessRuleError, match="格式"):
        service.create_reservation("V001", "U001", BOOKING_DATE, start, end)


@pytest.mark.parametrize(
    "start,end",
    [
        ("10:00", "11:00"),
        ("09:30", "10:30"),
        ("10:30", "11:30"),
        ("09:00", "12:00"),
    ],
)
def test_reservation_rejects_overlapping_slots(service, start: str, end: str) -> None:
    service.create_reservation("V001", "U001", BOOKING_DATE, "10:00", "11:00")
    with pytest.raises(BusinessRuleError, match="已被预约"):
        service.create_reservation("V001", "U002", BOOKING_DATE, start, end)


def test_back_to_back_reservation_is_allowed(service) -> None:
    first = service.create_reservation("V001", "U001", BOOKING_DATE, "10:00", "11:00")
    second = service.create_reservation("V001", "U002", BOOKING_DATE, "11:00", "12:00")
    assert first.reservation_id != second.reservation_id


def test_cancelled_slot_no_longer_blocks_another_reservation(service) -> None:
    first = service.create_reservation("V001", "U001", BOOKING_DATE, "10:00", "11:00")
    service.cancel_reservation(first.reservation_id, "U001")
    service.create_reservation("V001", "U002", BOOKING_DATE, "10:00", "11:00")
    assert first.status is ReservationStatus.CANCELLED


def test_reservation_on_different_venue_does_not_conflict(service) -> None:
    service.create_reservation("V001", "U001", BOOKING_DATE, "10:00", "11:00")
    reservation = service.create_reservation("V002", "U001", BOOKING_DATE, "10:00", "11:00")
    assert reservation.venue_id == "V002"


def test_cancellation_returns_refund_and_updates_status(service) -> None:
    reservation = service.create_reservation("V002", "U001", BOOKING_DATE, "10:00", "11:30")
    cancelled = service.cancel_reservation(reservation.reservation_id, "U001")
    assert cancelled.status is ReservationStatus.CANCELLED
    assert cancelled.refund_amount == Decimal("194.40")


def test_cancellation_rejects_wrong_owner_missing_record_and_second_cancel(service) -> None:
    reservation = service.create_reservation("V001", "U001", BOOKING_DATE, "10:00", "11:00")
    with pytest.raises(BusinessRuleError, match="本人"):
        service.cancel_reservation(reservation.reservation_id, "U002")
    with pytest.raises(BusinessRuleError, match="不存在"):
        service.cancel_reservation("R9999", "U001")
    service.cancel_reservation(reservation.reservation_id, "U001")
    with pytest.raises(BusinessRuleError, match="已经取消"):
        service.cancel_reservation(reservation.reservation_id, "U001")


def test_cancellation_rejects_when_less_than_two_hours_remain(service) -> None:
    reservation = service.create_reservation("V001", "U001", BOOKING_DATE, "10:00", "11:00")
    service._now_provider = lambda: reservation.start_at.replace(hour=8, minute=1)
    with pytest.raises(BusinessRuleError, match="不足 2 小时"):
        service.cancel_reservation(reservation.reservation_id, "U001")


def test_cancellation_allows_exact_two_hour_boundary(service) -> None:
    reservation = service.create_reservation("V001", "U001", BOOKING_DATE, "10:00", "11:00")
    service._now_provider = lambda: reservation.start_at.replace(hour=8, minute=0)
    assert service.cancel_reservation(reservation.reservation_id, "U001").status is ReservationStatus.CANCELLED


def test_user_reservations_are_filtered_and_sorted_newest_first(service) -> None:
    first = service.create_reservation("V001", "U001", BOOKING_DATE, "10:00", "11:00")
    second = service.create_reservation("V002", "U001", BOOKING_DATE, "12:00", "13:00")
    service.create_reservation("V003", "U002", BOOKING_DATE, "10:00", "11:00")
    records = service.list_user_reservations("U001")
    assert [item.reservation_id for item in records] == [second.reservation_id, first.reservation_id]
    assert service.venue_for(second).name == "果岭训练区"


def test_missing_reservation_and_venue_report_clear_errors(service) -> None:
    with pytest.raises(BusinessRuleError, match="预约记录不存在"):
        service.get_reservation("R404")
    with pytest.raises(BusinessRuleError, match="场地不存在"):
        service.get_venue("V404")

