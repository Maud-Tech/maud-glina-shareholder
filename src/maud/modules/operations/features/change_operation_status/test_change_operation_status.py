from datetime import UTC, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

import pytest

from maud.modules.operations.conftest import StaticPriceReader as FixedPriceReader
from maud.modules.operations.domain.operation import CustomerType, OperationAction, OperationType
from maud.modules.operations.features.change_operation_status.handler import (
    ChangeOperationStatusCommand,
)
from maud.modules.operations.features.change_operation_status.handler import (
    execute as change_status,
)
from maud.modules.operations.features.change_operation_status.schemas import (
    OperationStatusResponse,
)
from maud.modules.operations.features.create_operation.handler import (
    CreateOperationCommand,
)
from maud.modules.operations.features.create_operation.handler import (
    execute as create_operation,
)
from maud.modules.operations.features.create_operation.schemas import OperationResponse
from maud.modules.operations.models import Operation, PolicyBalance, PositionBalance
from maud.shared.clock import FixedClock
from maud.shared.errors import ConflictError, DomainError

pytestmark = pytest.mark.django_db
type Customer = Any
type Policy = Any
PAID_AT = datetime(2026, 12, 5, 12, tzinfo=UTC)


def create(
    operation_type: OperationType,
    customer_type: CustomerType = CustomerType.CLIENT,
    reference: str | None = "glina-cus-000123",
    *,
    key: str = "create-1",
) -> OperationResponse:
    return create_operation(
        CreateOperationCommand(
            customer_type=customer_type,
            customer_external_reference=reference,
            product_code="202612000001",
            operation_type=operation_type,
            amount=Decimal("1000"),
            currency="USD",
            idempotency_key=key,
        ),
        FixedPriceReader(Decimal("10")),
    )


def settle(
    operation_id: UUID, *, key: str = "settle-1", amount: Decimal = Decimal("1000")
) -> OperationStatusResponse:
    return change_status(
        ChangeOperationStatusCommand(
            operation_id=operation_id,
            action=OperationAction.SETTLE.value,
            idempotency_key=key,
            paid_amount=amount,
            currency="USD",
            paid_at=PAID_AT,
            payment_reference=f"payment-{key}",
        )
    )


def cancel(operation_id: UUID, *, key: str = "cancel-1") -> OperationStatusResponse:
    return change_status(
        ChangeOperationStatusCommand(
            operation_id=operation_id,
            action=OperationAction.CANCEL.value,
            idempotency_key=key,
            reason="Cliente desistiu",
        )
    )


def test_settled_buy_moves_reserved_quantity_to_customer_position(
    client_customer: Customer,
    policy_balance: PolicyBalance,
    policy: Policy,
    operation_clock: FixedClock,
) -> None:
    operation = create(OperationType.BUY)
    settle(operation.operation_id)
    policy_balance.refresh_from_db()
    position = PositionBalance.objects.get(customer=client_customer, policy=policy)
    assert policy_balance.glina_quantity == Decimal("900")
    assert policy_balance.reserved_quantity == 0
    assert policy_balance.available_quantity == Decimal("900")
    assert position.quantity == Decimal("100")
    assert position.available_quantity == Decimal("100")


def test_canceled_buy_releases_policy_reservation(
    client_customer: Customer,
    policy_balance: PolicyBalance,
    operation_clock: FixedClock,
) -> None:
    operation = create(OperationType.BUY)
    cancel(operation.operation_id)
    policy_balance.refresh_from_db()
    assert policy_balance.glina_quantity == Decimal("1000")
    assert policy_balance.reserved_quantity == 0
    assert policy_balance.available_quantity == Decimal("1000")


def test_settled_sell_moves_customer_quantity_to_glina_inventory(
    client_position: PositionBalance,
    policy_balance: PolicyBalance,
    operation_clock: FixedClock,
) -> None:
    operation = create(OperationType.SELL)
    settle(operation.operation_id)
    client_position.refresh_from_db()
    policy_balance.refresh_from_db()
    assert client_position.quantity == Decimal("100")
    assert client_position.reserved_quantity == 0
    assert policy_balance.glina_quantity == Decimal("900")


def test_canceled_sell_releases_customer_reservation(
    client_position: PositionBalance,
    policy_balance: PolicyBalance,
    operation_clock: FixedClock,
) -> None:
    operation = create(OperationType.SELL)
    cancel(operation.operation_id)
    client_position.refresh_from_db()
    assert client_position.quantity == Decimal("200")
    assert client_position.available_quantity == Decimal("200")


def test_settled_contribution_increases_issued_and_glina_quantities(
    glina_customer: Customer,
    policy_balance: PolicyBalance,
    operation_clock: FixedClock,
) -> None:
    operation = create(OperationType.CONTRIBUTION, CustomerType.GLINA, None)
    settle(operation.operation_id)
    policy_balance.refresh_from_db()
    assert policy_balance.issued_quantity == Decimal("1100")
    assert policy_balance.glina_quantity == Decimal("1100")


def test_settled_client_redemption_reduces_position_and_issued_quantity(
    client_position: PositionBalance,
    policy_balance: PolicyBalance,
    operation_clock: FixedClock,
) -> None:
    operation = create(OperationType.REDEMPTION)
    settle(operation.operation_id)
    client_position.refresh_from_db()
    policy_balance.refresh_from_db()
    assert client_position.quantity == Decimal("100")
    assert policy_balance.issued_quantity == Decimal("900")
    assert policy_balance.glina_quantity == Decimal("800")


def test_settled_glina_redemption_reduces_issued_and_glina_quantities(
    glina_customer: Customer,
    policy_balance: PolicyBalance,
    operation_clock: FixedClock,
) -> None:
    operation = create(OperationType.REDEMPTION, CustomerType.GLINA, None)
    settle(operation.operation_id)
    policy_balance.refresh_from_db()
    assert policy_balance.issued_quantity == Decimal("900")
    assert policy_balance.glina_quantity == Decimal("900")


def test_settlement_with_different_amount_is_rejected_with_422(
    client_customer: Customer,
    policy_balance: PolicyBalance,
    operation_clock: FixedClock,
) -> None:
    operation = create(OperationType.BUY)
    with pytest.raises(DomainError) as error:
        settle(operation.operation_id, amount=Decimal("999"))
    assert error.value.code == "payment_amount_mismatch"


def test_settlement_with_different_currency_is_rejected_with_422(
    client_customer: Customer,
    policy_balance: PolicyBalance,
    operation_clock: FixedClock,
) -> None:
    operation = create(OperationType.BUY)
    with pytest.raises(DomainError) as error:
        change_status(
            ChangeOperationStatusCommand(
                operation.operation_id,
                OperationAction.SETTLE.value,
                "settle-currency",
                Decimal("1000"),
                "BRL",
                PAID_AT,
                "payment-currency",
            )
        )
    assert error.value.code == "payment_currency_mismatch"


def test_final_operation_cannot_change_status(
    client_customer: Customer,
    policy_balance: PolicyBalance,
    operation_clock: FixedClock,
) -> None:
    operation = create(OperationType.BUY)
    settle(operation.operation_id)
    with pytest.raises(ConflictError) as error:
        cancel(operation.operation_id, key="cancel-after-settle")
    assert error.value.code == "operation_already_final"


def test_repeated_status_request_with_same_key_applies_transition_once(
    client_customer: Customer,
    policy_balance: PolicyBalance,
    operation_clock: FixedClock,
) -> None:
    operation = create(OperationType.BUY)
    first = settle(operation.operation_id)
    second = settle(operation.operation_id)
    policy_balance.refresh_from_db()
    assert second == first
    assert policy_balance.glina_quantity == Decimal("900")
    assert Operation.objects.get(pk=operation.operation_id).status == "SETTLED"
