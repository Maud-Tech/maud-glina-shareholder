from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

import pytest

from maud.modules.operations.conftest import StaticPriceReader
from maud.modules.operations.domain.operation import CustomerType, OperationAction, OperationType
from maud.modules.operations.features.change_operation_status.handler import (
    ChangeOperationStatusCommand,
)
from maud.modules.operations.features.change_operation_status.handler import (
    execute as change_status,
)
from maud.modules.operations.features.create_operation.handler import CreateOperationCommand
from maud.modules.operations.features.create_operation.handler import execute as create_operation
from maud.modules.operations.models import PolicyBalance, PositionBalance
from maud.shared.clock import FixedClock
from maud.shared.models import OutboxEvent

pytestmark = pytest.mark.django_db
PAID_AT = datetime(2026, 12, 5, 12, tzinfo=UTC)


def create_and_settle(
    operation_type: OperationType,
    *,
    customer_type: CustomerType = CustomerType.CLIENT,
    reference: str | None = "glina-cus-000123",
) -> None:
    operation = create_operation(
        CreateOperationCommand(
            customer_type=customer_type,
            customer_external_reference=reference,
            product_code="202612000001",
            operation_type=operation_type,
            amount=Decimal("1000"),
            currency="USD",
            idempotency_key=f"create-management-{operation_type.value}",
        ),
        StaticPriceReader(Decimal("10")),
    )
    change_status(
        ChangeOperationStatusCommand(
            operation_id=operation.operation_id,
            action=OperationAction.SETTLE.value,
            idempotency_key=f"settle-management-{operation_type.value}",
            paid_amount=Decimal("1000"),
            currency="USD",
            paid_at=PAID_AT,
            payment_reference=f"payment-management-{operation_type.value}",
        )
    )


def test_settled_contribution_publishes_management_capital_movement(
    glina_customer: Any,
    policy_balance: PolicyBalance,
    operation_clock: FixedClock,
) -> None:
    create_and_settle(OperationType.CONTRIBUTION, customer_type=CustomerType.GLINA, reference=None)

    event = OutboxEvent.objects.get(event_type="management.capital_movement_settled")
    assert event.payload == {
        "operation_id": event.aggregate_id,
        "product_code": "202612000001",
        "operation_type": "CONTRIBUTION",
        "paid_amount": "1000.00",
        "currency": "USD",
        "paid_at": PAID_AT.isoformat(),
        "payment_reference": "payment-management-0",
    }


def test_settled_redemption_publishes_management_capital_movement(
    client_position: PositionBalance,
    policy_balance: PolicyBalance,
    operation_clock: FixedClock,
) -> None:
    create_and_settle(OperationType.REDEMPTION)

    assert OutboxEvent.objects.filter(
        event_type="management.capital_movement_settled",
        payload__operation_type="REDEMPTION",
    ).exists()


def test_unsettled_or_secondary_operation_does_not_publish_management_movement(
    client_customer: Any,
    policy_balance: PolicyBalance,
    operation_clock: FixedClock,
) -> None:
    create_and_settle(OperationType.BUY)

    assert not OutboxEvent.objects.filter(event_type="management.capital_movement_settled").exists()
