from __future__ import annotations

from collections.abc import Callable
from datetime import date, datetime, time, timedelta
from decimal import Decimal, ROUND_HALF_UP
from typing import Any

from .models import Reservation, ReservationStatus, User, Venue


class BusinessRuleError(ValueError):
    """表示用户输入违反预约业务规则。"""


MONEY_UNIT = Decimal("0.01")


class BookingService:
    """内存版预约服务，便于在实验中隔离测试业务规则。"""

    def __init__(self, now_provider: Callable[[], datetime] | None = None) -> None:
        self._now_provider = now_provider or datetime.now
        self._users: dict[str, User] = {}
        self._venues: dict[str, Venue] = {}
        self._reservations: dict[str, Reservation] = {}
        self._reservation_sequence = 0
        self._seed_data()

    @property
    def now(self) -> datetime:
        return self._now_provider()

    def _seed_data(self) -> None:
        users = [
            User("U001", "林晓", "13800001111", "Golf123", True),
            User("U002", "周宁", "13900002222", "Golf456", False),
        ]
        venues = [
            Venue(
                "V001",
                "湖畔普通打位",
                "普通打位",
                "东区",
                Decimal("120.00"),
                4,
                time(8, 0),
                time(22, 0),
                "面向日常练习，包含基础球位与照明设施。",
            ),
            Venue(
                "V002",
                "果岭训练区",
                "推杆果岭",
                "南区",
                Decimal("180.00"),
                6,
                time(9, 0),
                time(21, 0),
                "适合推杆与短杆训练，可预约多人练习时段。",
            ),
            Venue(
                "V003",
                "智能挥杆分析室",
                "智能分析",
                "北区",
                Decimal("260.00"),
                4,
                time(10, 0),
                time(20, 0),
                "配置挥杆视频采集与动作分析演示环境。",
            ),
        ]
        self._users = {user.user_id: user for user in users}
        self._venues = {venue.venue_id: venue for venue in venues}

    def get_user(self, user_id: str) -> User | None:
        return self._users.get(user_id)

    def login(self, phone: str, password: str) -> User:
        if not phone or not password:
            raise BusinessRuleError("请输入手机号和密码。")
        for user in self._users.values():
            if user.phone == phone and user.password == password:
                return user
        raise BusinessRuleError("手机号或密码错误。")

    def list_venues(self, query: str = "", venue_type: str = "") -> list[Venue]:
        keyword = query.strip().casefold()
        selected_type = venue_type.strip()
        results: list[Venue] = []
        for venue in self._venues.values():
            searchable = f"{venue.name} {venue.area} {venue.venue_type} {venue.description}".casefold()
            if keyword and keyword not in searchable:
                continue
            if selected_type and venue.venue_type != selected_type:
                continue
            results.append(venue)
        return sorted(results, key=lambda item: item.venue_id)

    def get_venue(self, venue_id: str) -> Venue:
        venue = self._venues.get(venue_id)
        if venue is None:
            raise BusinessRuleError("所选场地不存在。")
        return venue

    @staticmethod
    def _parse_time(value: Any, field_name: str) -> time:
        if isinstance(value, time):
            return value
        try:
            return datetime.strptime(str(value), "%H:%M").time()
        except (TypeError, ValueError) as exc:
            raise BusinessRuleError(f"{field_name}格式应为 HH:MM。") from exc

    def create_reservation(
        self,
        venue_id: str,
        user_id: str,
        booking_date: date,
        start_time: str | time,
        end_time: str | time,
        party_size: int = 1,
        notes: str = "",
    ) -> Reservation:
        venue = self.get_venue(venue_id)
        user = self.get_user(user_id)
        if user is None:
            raise BusinessRuleError("预约用户不存在。")

        start = self._parse_time(start_time, "开始时间")
        end = self._parse_time(end_time, "结束时间")
        start_at = datetime.combine(booking_date, start)
        end_at = datetime.combine(booking_date, end)

        if start_at <= self.now:
            raise BusinessRuleError("只能预约未来时段。")
        if end_at <= start_at:
            raise BusinessRuleError("结束时间必须晚于开始时间。")

        duration_minutes = int((end_at - start_at).total_seconds() // 60)
        if duration_minutes < 30:
            raise BusinessRuleError("单次预约时长不得少于 30 分钟。")
        if duration_minutes % 30 != 0:
            raise BusinessRuleError("预约时长必须为 30 分钟的整数倍。")
        if start < venue.open_time or end > venue.close_time:
            raise BusinessRuleError(
                f"该场地开放时间为 {venue.open_time:%H:%M}-{venue.close_time:%H:%M}。"
            )
        if party_size < 1:
            raise BusinessRuleError("预约人数至少为 1 人。")
        if party_size > venue.capacity:
            raise BusinessRuleError(f"该场地最多容纳 {venue.capacity} 人。")

        for existing in self._reservations.values():
            overlaps = existing.start_at < end_at and existing.end_at > start_at
            if (
                existing.venue_id == venue_id
                and existing.booking_date == booking_date
                and existing.status is ReservationStatus.CONFIRMED
                and overlaps
            ):
                raise BusinessRuleError("该时段已被预约，请选择其他时间。")

        hours = Decimal(duration_minutes) / Decimal(60)
        price = (venue.hourly_rate * hours).quantize(MONEY_UNIT, rounding=ROUND_HALF_UP)
        if user.is_member:
            price = (price * Decimal("0.90")).quantize(MONEY_UNIT, rounding=ROUND_HALF_UP)

        self._reservation_sequence += 1
        reservation = Reservation(
            reservation_id=f"R{self._reservation_sequence:04d}",
            venue_id=venue_id,
            user_id=user_id,
            booking_date=booking_date,
            start_time=start,
            end_time=end,
            party_size=party_size,
            notes=notes.strip(),
            total_price=price,
            created_at=self.now,
        )
        self._reservations[reservation.reservation_id] = reservation
        return reservation

    def get_reservation(self, reservation_id: str) -> Reservation:
        reservation = self._reservations.get(reservation_id)
        if reservation is None:
            raise BusinessRuleError("预约记录不存在。")
        return reservation

    def list_user_reservations(self, user_id: str) -> list[Reservation]:
        reservations = [
            reservation
            for reservation in self._reservations.values()
            if reservation.user_id == user_id
        ]
        return sorted(
            reservations,
            key=lambda item: (item.booking_date, item.start_time, item.reservation_id),
            reverse=True,
        )

    def cancel_reservation(self, reservation_id: str, user_id: str) -> Reservation:
        reservation = self.get_reservation(reservation_id)
        if reservation.user_id != user_id:
            raise BusinessRuleError("只能取消本人的预约。")
        if reservation.status is ReservationStatus.CANCELLED:
            raise BusinessRuleError("该预约已经取消。")
        if reservation.start_at - self.now < timedelta(hours=2):
            raise BusinessRuleError("距离开场不足 2 小时，无法取消。")

        reservation.status = ReservationStatus.CANCELLED
        reservation.refund_amount = (
            reservation.total_price * Decimal("0.80")
        ).quantize(MONEY_UNIT, rounding=ROUND_HALF_UP)
        return reservation

    def venue_for(self, reservation: Reservation) -> Venue:
        return self.get_venue(reservation.venue_id)

