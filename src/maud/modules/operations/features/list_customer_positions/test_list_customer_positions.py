import uuid
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any

import pytest
from django.apps import apps
from django.utils import timezone

from maud.modules.operations.conftest import StaticPriceReader
from maud.modules.operations.features.list_customer_positions import handler
from maud.modules.operations.features.list_customer_positions.handler import (
    ListCustomerPositionsQuery,
    execute,
)
from maud.modules.operations.models import (
    MovementPhase,
    Operation,
    OperationPricing,
    PositionBalance,
    PositionMovement,
)
from maud.modules.operations.ports import PriceQuote, PriceReadError
from maud.shared.testing import ApiClient

pytestmark = pytest.mark.django_db
type Customer = Any
type Policy = Any

REFERENCE = "glina-cus-000123"


def at(day: int, hour: int = 12) -> datetime:
    return datetime(2026, 12, day, hour, tzinfo=UTC)


def move(
    customer: Customer,
    policy: Policy,
    *,
    quantity: str,
    reserved: str = "0",
    effective_at: datetime,
    revision: int = 1,
    operation: Operation | None = None,
) -> Operation:
    """Grava um movimento da posição (com a operação e o preço que ele exige)."""
    if operation is None:
        operation = Operation.objects.create(
            operation_type=2,
            customer=customer,
            policy=policy,
            total_amount=Decimal("1000.00"),
            currency="USD",
            status="SETTLED",
            trade_date=effective_at.date(),
            settlement_date=effective_at.date(),
            paid_amount=Decimal("1000.00"),
            paid_currency="USD",
            paid_at=effective_at,
            payment_reference=f"payment-{uuid.uuid4().hex}",
            cancellation_reason="",
        )
    pricing = OperationPricing.objects.create(
        operation=operation,
        version=revision,
        unit_price=Decimal("10"),
        price_reference_date=effective_at.date(),
        quantity=Decimal("100"),
        rounding_residual=Decimal("0"),
        price_status="FINAL",
        is_default=False,
        reason="",
    )
    PositionMovement.objects.create(
        operation=operation,
        pricing=pricing,
        customer=customer,
        policy=policy,
        phase=MovementPhase.SETTLEMENT,
        revision=revision,
        quantity_delta=Decimal(quantity),
        reserved_delta=Decimal(reserved),
        effective_at=effective_at,
        recorded_at=effective_at,
    )
    return operation


def other_policy() -> Policy:
    return apps.get_model("policies", "Policy").objects.create(
        management_policy_id=uuid.uuid4(),
        product_code="202612000002",
        name="Apólice B",
        currency="USD",
        synced_at=timezone.now(),
    )


def query(start: date, end: date) -> ListCustomerPositionsQuery:
    return ListCustomerPositionsQuery(REFERENCE, start, end)


def test_position_for_one_day_returns_quantity_at_end_of_day(
    client_customer: Customer, policy: Policy
) -> None:
    """Início igual ao fim: a posição daquele dia, contando o que entrou até a meia-noite."""
    move(client_customer, policy, quantity="10", effective_at=at(1))
    move(client_customer, policy, quantity="5", effective_at=at(2, 1))

    (line,) = execute(query(date(2026, 12, 1), date(2026, 12, 1)), StaticPriceReader(Decimal("2")))

    assert line.position_date == date(2026, 12, 1)
    assert line.quantity == "10.00000000"


def test_position_for_a_period_returns_one_line_per_day_and_policy(
    client_customer: Customer, policy: Policy
) -> None:
    second = other_policy()
    move(client_customer, policy, quantity="10", effective_at=at(1))
    move(client_customer, second, quantity="3", effective_at=at(2))

    lines = execute(query(date(2026, 12, 1), date(2026, 12, 3)), StaticPriceReader(Decimal("2")))

    assert [(line.position_date.day, line.product_code, line.quantity) for line in lines] == [
        (1, "202612000001", "10.00000000"),
        (1, "202612000002", "0.00000000"),
        (2, "202612000001", "10.00000000"),
        (2, "202612000002", "3.00000000"),
        (3, "202612000001", "10.00000000"),
        (3, "202612000002", "3.00000000"),
    ]


def test_policy_sold_out_keeps_appearing_with_zero(
    client_customer: Customer, policy: Policy
) -> None:
    move(client_customer, policy, quantity="10", effective_at=at(1))
    move(client_customer, policy, quantity="-10", effective_at=at(2))

    lines = execute(query(date(2026, 12, 2), date(2026, 12, 3)), StaticPriceReader(Decimal("2")))

    assert [line.quantity for line in lines] == ["0.00000000", "0.00000000"]
    assert [line.market_value for line in lines] == ["0." + "0" * 20] * 2


def test_reserved_quantity_is_shown_apart_from_available(
    client_customer: Customer, policy: Policy
) -> None:
    move(client_customer, policy, quantity="10", effective_at=at(1))
    move(client_customer, policy, quantity="0", reserved="4", effective_at=at(1, 15))

    (line,) = execute(query(date(2026, 12, 1), date(2026, 12, 1)), StaticPriceReader(Decimal("2")))

    assert (line.quantity, line.reserved_quantity, line.available_quantity) == (
        "10.00000000",
        "4.00000000",
        "6.00000000",
    )


def test_repricing_corrects_past_days(client_customer: Customer, policy: Policy) -> None:
    """A reprecificação grava a diferença com a data original: o dia passado já sai corrigido."""
    operation = move(client_customer, policy, quantity="10", effective_at=at(1))
    move(
        client_customer,
        policy,
        quantity="-0.5",
        effective_at=at(1),
        revision=2,
        operation=operation,
    )

    (line,) = execute(query(date(2026, 12, 1), date(2026, 12, 1)), StaticPriceReader(Decimal("2")))

    assert line.quantity == "9.50000000"


def test_each_line_carries_position_id_price_and_market_value(
    client_customer: Customer, policy: Policy
) -> None:
    move(client_customer, policy, quantity="3.12345678", effective_at=at(1))
    position = PositionBalance.objects.create(
        customer=client_customer,
        policy=policy,
        quantity=Decimal("3.12345678"),
        available_quantity=Decimal("3.12345678"),
    )

    (line,) = execute(
        query(date(2026, 12, 1), date(2026, 12, 1)),
        StaticPriceReader(Decimal("10.123456789012")),
    )

    assert line.position_id == position.id
    assert line.customer_external_reference == REFERENCE
    assert line.unit_price == "10.123456789012"
    assert line.currency == "USD"
    assert line.price_reference_date == date(2026, 12, 1)
    assert line.price_status == "FINAL"
    assert line.is_default_price is False
    assert line.market_value == "31.62017974467656090136"  # 3.12345678 × 10.123456789012, exato


def test_day_without_price_uses_default_price_flagged(
    client_customer: Customer, policy: Policy
) -> None:
    move(client_customer, policy, quantity="1", effective_at=at(1))

    (line,) = execute(
        query(date(2026, 12, 1), date(2026, 12, 1)),
        StaticPriceReader(Decimal("10"), is_default=True),
    )

    assert line.is_default_price is True


def test_customer_without_movements_returns_empty_list(client_customer: Customer) -> None:
    assert (
        execute(query(date(2026, 12, 1), date(2026, 12, 1)), StaticPriceReader(Decimal("1"))) == []
    )


def test_unknown_customer_returns_404_customer_not_found(api: ApiClient) -> None:
    response = api.get(
        "/positions",
        {
            "customer_external_reference": "nobody",
            "start_date": "2026-12-01",
            "end_date": "2026-12-01",
        },
    )

    assert response.status_code == 404
    assert response.json()["code"] == "customer_not_found"


def test_start_after_end_is_refused_with_400(api: ApiClient, client_customer: Customer) -> None:
    response = api.get(
        "/positions",
        {
            "customer_external_reference": REFERENCE,
            "start_date": "2026-12-02",
            "end_date": "2026-12-01",
        },
    )

    assert response.status_code == 400
    assert response.json()["code"] == "invalid_date_range"


def test_range_above_366_days_is_refused_with_400(
    api: ApiClient, client_customer: Customer
) -> None:
    response = api.get(
        "/positions",
        {
            "customer_external_reference": REFERENCE,
            "start_date": "2026-01-01",
            "end_date": "2027-01-02",
        },
    )

    assert response.status_code == 400
    assert response.json()["code"] == "date_range_too_large"


def test_management_down_returns_503(
    api: ApiClient, client_customer: Customer, policy: Policy, monkeypatch: pytest.MonkeyPatch
) -> None:
    class DownPriceReader:
        def get_price(self, *, product_code: str, currency: str, on: date) -> PriceQuote:
            raise PriceReadError("Management indisponível")

    move(client_customer, policy, quantity="1", effective_at=at(1))
    monkeypatch.setattr(handler, "get_price_reader", DownPriceReader)

    response = api.get(
        "/positions",
        {
            "customer_external_reference": REFERENCE,
            "start_date": "2026-12-01",
            "end_date": "2026-12-01",
        },
    )

    assert response.status_code == 503
    assert response.json()["code"] == "price_unavailable"
