"""Roteiro de teste: aporte e resgate da Glina criados e liquidados no dia do roteiro."""

from collections.abc import Iterator
from datetime import date
from decimal import Decimal
from typing import Any

import pytest

from maud.modules.operations.conftest import StaticPriceReader
from maud.modules.operations.features.run_scenario_capital_movements.handler import (
    ScenarioCapitalMovement,
    execute,
)
from maud.modules.operations.models import Operation
from maud.modules.operations.ports import configure_price_reader, get_price_reader
from maud.shared.models import OutboxEvent

pytestmark = pytest.mark.django_db

FIRST, LATER = date(2026, 11, 3), date(2026, 11, 18)
MOVEMENTS = (
    ScenarioCapitalMovement(1, FIRST, "CONTRIBUTION", Decimal("1000000.00")),
    ScenarioCapitalMovement(2, LATER, "REDEMPTION", Decimal("150000.00")),
)


@pytest.fixture(autouse=True)
def price_of_100() -> Iterator[None]:
    try:
        previous = get_price_reader()
    except RuntimeError:
        previous = None
    configure_price_reader(StaticPriceReader(Decimal("100")))
    yield
    if previous is not None:
        configure_price_reader(previous)


def run(policy: Any, on: date) -> Any:
    return execute(policy.product_code, "USD", MOVEMENTS, on)


def test_contribution_is_created_and_settled_on_the_scenario_day(policy: Any) -> None:
    settled = run(policy, FIRST)

    operation = Operation.objects.get()
    assert [item.quantity for item in settled] == [Decimal("10000")]
    assert (operation.status, operation.trade_date, operation.settlement_date) == (
        "SETTLED",
        FIRST,
        FIRST,
    )
    event = OutboxEvent.objects.get(event_type="management.capital_movement_settled")
    assert event.payload["paid_at"].startswith("2026-11-03")


def test_other_days_movements_are_left_for_their_day(policy: Any) -> None:
    assert run(policy, date(2026, 11, 4)) == ()
    assert not Operation.objects.exists()


def test_running_the_day_again_does_not_duplicate(policy: Any) -> None:
    run(policy, FIRST)

    run(policy, FIRST)

    assert Operation.objects.count() == 1
    assert OutboxEvent.objects.filter(event_type="management.capital_movement_settled").count() == 1


def test_redemption_uses_the_stock_from_the_earlier_contribution(policy: Any) -> None:
    run(policy, FIRST)

    settled = run(policy, LATER)

    assert [(item.type, item.quantity) for item in settled] == [("REDEMPTION", Decimal("1500"))]
    assert Operation.objects.filter(status="SETTLED").count() == 2
