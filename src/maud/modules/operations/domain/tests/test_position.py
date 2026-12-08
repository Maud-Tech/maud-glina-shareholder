"""Posição no fim de cada dia e valor exato, sem banco."""

from datetime import UTC, date, datetime
from decimal import Decimal

from maud.modules.operations.domain.position import (
    MovementDelta,
    daily_quantities,
    market_value,
)


def at(day: int, hour: int = 12) -> datetime:
    return datetime(2026, 12, day, hour, tzinfo=UTC)


def test_day_closes_at_midnight_utc() -> None:
    late = MovementDelta(at(1, 23), Decimal("5"), Decimal("0"))
    next_day = MovementDelta(at(2, 0), Decimal("7"), Decimal("0"))

    days = daily_quantities([late, next_day], date(2026, 12, 1), date(2026, 12, 2))

    assert [day.quantity for day in days] == [Decimal("5"), Decimal("12")]


def test_movements_before_the_period_count_from_the_first_day() -> None:
    before = MovementDelta(datetime(2026, 11, 20, tzinfo=UTC), Decimal("10"), Decimal("0"))

    days = daily_quantities([before], date(2026, 12, 1), date(2026, 12, 1))

    assert days[0].quantity == Decimal("10")


def test_days_without_position_are_zero() -> None:
    bought = MovementDelta(at(1), Decimal("10"), Decimal("0"))
    sold = MovementDelta(at(2), Decimal("-10"), Decimal("0"))

    days = daily_quantities([sold, bought], date(2026, 12, 1), date(2026, 12, 3))

    assert [day.quantity for day in days] == [Decimal("10"), Decimal("0"), Decimal("0")]


def test_available_is_quantity_minus_reserved() -> None:
    owned = MovementDelta(at(1), Decimal("10"), Decimal("0"))
    reserved = MovementDelta(at(1, 13), Decimal("0"), Decimal("4"))

    (day,) = daily_quantities([owned, reserved], date(2026, 12, 1), date(2026, 12, 1))

    assert (day.quantity, day.reserved_quantity, day.available_quantity) == (
        Decimal("10"),
        Decimal("4"),
        Decimal("6"),
    )


def test_market_value_keeps_every_decimal_place() -> None:
    quantity = Decimal("12345678901234567890.12345678")
    price = Decimal("987654321098765432.123456789012")

    value = market_value(quantity, price)

    assert value == Decimal("12193263113702179522786160618544734156.54199056232056090136")
