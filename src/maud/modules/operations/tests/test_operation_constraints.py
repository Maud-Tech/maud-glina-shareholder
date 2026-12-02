"""O banco recusa sozinho o que as regras da boleta e da posição proíbem (constraints)."""

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any

import pytest
from django.db import IntegrityError, transaction

from maud.modules.customers.models import Customer
from maud.modules.operations.models import Operation, Position
from maud.modules.policies.models import Policy, PolicyPrice

pytestmark = pytest.mark.django_db

TODAY = date(2026, 12, 2)


@pytest.fixture
def setup() -> dict[str, Any]:
    policy = Policy.objects.create(
        management_policy_id=uuid.uuid4(),
        total_pieces=Decimal("1000"),
        synced_at=datetime.fromisoformat("2026-12-02T09:00:00+00:00"),
    )
    price = PolicyPrice.objects.create(
        policy=policy, price_date=date(2026, 12, 1), unit_price=Decimal("100"), version=1
    )
    return {
        "glina": Customer.objects.create(customer_type="GLINA"),
        "client": Customer.objects.create(external_reference="glina-1"),
        "policy": policy,
        "price": price,
    }


def operation_fields(setup: dict[str, Any], **overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "operation_type": 2,
        "customer": setup["client"],
        "policy": setup["policy"],
        "price": setup["price"],
        "unit_price": Decimal("100"),
        "quantity": Decimal("10"),
        "total_amount": Decimal("1000"),
        "currency": "BRL",
        "trade_date": TODAY,
    }
    fields.update(overrides)
    return fields


def new_operation(setup: dict[str, Any], **overrides: object) -> Operation:
    return Operation.objects.create(**operation_fields(setup, **overrides))


def rejected(setup: dict[str, Any], **overrides: object) -> None:
    with pytest.raises(IntegrityError), transaction.atomic():
        new_operation(setup, **overrides)


def test_client_buy_and_glina_sell_are_linked(setup: dict[str, Any]) -> None:
    sell = new_operation(setup, operation_type=3, customer=setup["glina"], lot_method="FIFO")
    buy = new_operation(setup, related_operation=sell)

    assert buy.status == "RESERVED"
    assert buy.related_operation == sell


@pytest.mark.parametrize(
    "overrides",
    [
        {"operation_type": 4},
        {"total_amount": Decimal("0")},
        {"currency": "brl"},
        {"currency": "BR"},
        {"status": "DONE"},
        {"settlement_date": date(2026, 12, 1)},
    ],
)
def test_invalid_operation_is_rejected(setup: dict[str, Any], overrides: dict[str, object]) -> None:
    rejected(setup, **overrides)


def test_operation_without_price_is_accepted_only_without_quantity(setup: dict[str, Any]) -> None:
    new_operation(setup, price=None, unit_price=None, quantity=None)

    rejected(setup, price=None)
    rejected(setup, unit_price=None)
    rejected(setup, quantity=None)
    rejected(setup, quantity=Decimal("0"))


def test_sell_pointing_to_a_lot_needs_chosen_method(setup: dict[str, Any]) -> None:
    lot = new_operation(setup, status="SETTLED", settlement_date=TODAY)

    new_operation(setup, operation_type=3, lot_method="CHOSEN", opening_operation=lot)
    rejected(setup, operation_type=3, lot_method="FIFO", opening_operation=lot)
    rejected(setup, operation_type=3, opening_operation=lot)
    rejected(setup, operation_type=3, lot_method="CHOSEN")


def test_operation_related_to_itself_is_rejected(setup: dict[str, Any]) -> None:
    operation = new_operation(setup)
    operation.related_operation = operation
    with pytest.raises(IntegrityError), transaction.atomic():
        operation.save()


def position_fields(
    setup: dict[str, Any], lot: Operation, **overrides: object
) -> dict[str, object]:
    fields: dict[str, object] = {
        "position_date": TODAY,
        "customer": setup["client"],
        "policy": setup["policy"],
        "opening_operation": lot,
        "open_date": TODAY,
        "open_price": Decimal("100"),
        "quantity": Decimal("10"),
        "current_price": Decimal("101"),
        "price_reference_date": date(2026, 12, 1),
    }
    fields.update(overrides)
    return fields


def test_one_row_per_lot_per_day(setup: dict[str, Any]) -> None:
    lot = new_operation(setup, status="SETTLED", settlement_date=TODAY)
    Position.objects.create(**position_fields(setup, lot))
    Position.objects.create(**position_fields(setup, lot, position_date=date(2026, 12, 3)))

    with pytest.raises(IntegrityError), transaction.atomic():
        Position.objects.create(**position_fields(setup, lot))


@pytest.mark.parametrize(
    "overrides",
    [
        {"quantity": Decimal("0")},
        {"open_price": Decimal("0")},
        {"current_price": Decimal("0")},
        {"open_date": date(2026, 12, 3)},
        {"price_reference_date": date(2026, 12, 3)},
    ],
)
def test_invalid_position_is_rejected(setup: dict[str, Any], overrides: dict[str, object]) -> None:
    lot = new_operation(setup, status="SETTLED", settlement_date=TODAY)
    with pytest.raises(IntegrityError), transaction.atomic():
        Position.objects.create(**position_fields(setup, lot, **overrides))
