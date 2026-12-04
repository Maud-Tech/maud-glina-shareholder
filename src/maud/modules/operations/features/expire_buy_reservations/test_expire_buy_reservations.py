from datetime import timedelta
from decimal import Decimal
from typing import Any

import pytest
from django.conf import settings

from maud.modules.operations.conftest import StaticPriceReader as FixedPriceReader
from maud.modules.operations.domain.operation import CustomerType, OperationType
from maud.modules.operations.features.create_operation.handler import (
    CreateOperationCommand,
)
from maud.modules.operations.features.create_operation.handler import (
    execute as create_operation,
)
from maud.modules.operations.features.create_operation.schemas import OperationResponse
from maud.modules.operations.features.expire_buy_reservations.handler import execute
from maud.modules.operations.models import Operation, PolicyBalance
from maud.shared.clock import FixedClock

pytestmark = pytest.mark.django_db
type Customer = Any


def create_buy() -> OperationResponse:
    return create_operation(
        CreateOperationCommand(
            CustomerType.CLIENT,
            "glina-cus-000123",
            "202612000001",
            OperationType.BUY,
            Decimal("1000"),
            "USD",
            "expiring-buy",
        ),
        FixedPriceReader(Decimal("10")),
    )


def test_reserved_buy_expires_after_ten_calendar_days(
    client_customer: Customer,
    policy_balance: PolicyBalance,
    operation_clock: FixedClock,
) -> None:
    operation = create_buy()
    operation_clock.advance(timedelta(days=10))
    assert execute() == 1
    policy_balance.refresh_from_db()
    assert Operation.objects.get(pk=operation.operation_id).status == "EXPIRED"
    assert policy_balance.reserved_quantity == 0
    assert policy_balance.available_quantity == Decimal("1000")


def test_reserved_buy_does_not_expire_before_deadline(
    client_customer: Customer,
    policy_balance: PolicyBalance,
    operation_clock: FixedClock,
) -> None:
    operation = create_buy()
    operation_clock.advance(timedelta(days=9, hours=23, minutes=59))
    assert execute() == 0
    assert Operation.objects.get(pk=operation.operation_id).status == "RESERVED"


def test_buy_expiration_days_can_be_changed_by_configuration(
    client_customer: Customer,
    policy_balance: PolicyBalance,
    operation_clock: FixedClock,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "BUY_RESERVATION_DAYS", 2)
    operation = create_buy()
    operation_clock.advance(timedelta(days=2))
    assert execute() == 1
    assert Operation.objects.get(pk=operation.operation_id).status == "EXPIRED"


def test_repeated_expiration_job_does_not_release_quantity_twice(
    client_customer: Customer,
    policy_balance: PolicyBalance,
    operation_clock: FixedClock,
) -> None:
    create_buy()
    operation_clock.advance(timedelta(days=10))
    assert execute() == 1
    assert execute() == 0
    policy_balance.refresh_from_db()
    assert policy_balance.available_quantity == Decimal("1000")
