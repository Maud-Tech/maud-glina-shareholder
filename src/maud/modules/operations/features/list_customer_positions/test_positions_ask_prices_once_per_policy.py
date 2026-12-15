"""A posição pede os preços do período numa chamada por apólice, nunca um dia por vez."""

from datetime import date, timedelta
from decimal import Decimal

import pytest

from maud.modules.operations.features.list_customer_positions.handler import execute
from maud.modules.operations.features.list_customer_positions.test_list_customer_positions import (
    Customer,
    Policy,
    at,
    move,
    other_policy,
    query,
)
from maud.modules.operations.ports import PolicyPriceStatus, PriceQuote

pytestmark = pytest.mark.django_db


class CountingManagement:
    def __init__(self) -> None:
        self.daily_calls: list[tuple[str, date, date]] = []
        self.single_day_calls = 0

    def get_price(self, *, product_code: str, currency: str, on: date) -> PriceQuote:
        self.single_day_calls += 1
        raise AssertionError("posição não pode pedir um dia por vez")

    def get_daily_prices(
        self, *, product_code: str, currency: str, start_date: date, end_date: date
    ) -> dict[date, PriceQuote]:
        self.daily_calls.append((product_code, start_date, end_date))
        days = (end_date - start_date).days + 1
        return {
            start_date + timedelta(days=n): PriceQuote(
                Decimal("2"), currency, start_date + timedelta(days=n), PolicyPriceStatus.FINAL
            )
            for n in range(days)
        }


def test_positions_for_a_year_ask_management_once_per_policy(
    client_customer: Customer, policy: Policy
) -> None:
    """Um ano com 3 apólices: 3 chamadas à gestão, não ~1.100."""
    second = other_policy()
    third = type(second).objects.create(
        management_policy_id=__import__("uuid").uuid4(),
        product_code="202612000003",
        name="Apólice C",
        currency="USD",
        synced_at=second.synced_at,
    )
    for each in (policy, second, third):
        move(client_customer, each, quantity="1", effective_at=at(1))
    management = CountingManagement()
    start, end = date(2026, 1, 1), date(2026, 12, 31)

    lines = execute(query(start, end), management)

    assert len(lines) == 3 * 365
    assert management.single_day_calls == 0
    assert sorted(management.daily_calls) == [
        ("202612000001", start, end),
        ("202612000002", start, end),
        ("202612000003", start, end),
    ]
    assert {line.unit_price for line in lines} == {"2.000000000000"}
