from datetime import date, timedelta
from decimal import Decimal
from typing import Any

import pytest

from maud.modules.operations.conftest import StaticPriceReader as FixedPriceReader
from maud.modules.operations.domain.operation import CustomerType, OperationAction, OperationType
from maud.modules.operations.features.change_operation_status.handler import (
    ChangeOperationStatusCommand,
)
from maud.modules.operations.features.change_operation_status.handler import (
    execute as change_status,
)
from maud.modules.operations.features.create_operation.handler import (
    CreateOperationCommand,
)
from maud.modules.operations.features.create_operation.handler import (
    execute as create_operation,
)
from maud.modules.operations.features.create_operation.schemas import OperationResponse
from maud.modules.operations.features.reprice_operation.handler import (
    RepriceOperationCommand,
    execute,
)
from maud.modules.operations.models import (
    OperationPricing,
    PolicyBalance,
    PolicyMovement,
    PositionBalance,
    PositionMovement,
)
from maud.shared.clock import FixedClock
from maud.shared.errors import DomainError

pytestmark = pytest.mark.django_db
type Customer = Any
type Policy = Any


def create(operation_type: OperationType, amount: Decimal, key: str) -> OperationResponse:
    return create_operation(
        CreateOperationCommand(
            CustomerType.CLIENT,
            "glina-cus-000123",
            "202612000001",
            operation_type,
            amount,
            "USD",
            key,
        ),
        FixedPriceReader(Decimal("10")),
    )


def test_pending_buy_repricing_adjusts_policy_reservation(
    client_customer: Customer,
    policy_balance: PolicyBalance,
    operation_clock: FixedClock,
) -> None:
    operation = create(OperationType.BUY, Decimal("1000"), "buy")
    result = execute(
        RepriceOperationCommand(
            operation.operation_id, Decimal("8"), date(2026, 12, 4), "Preço corrigido"
        )
    )
    policy_balance.refresh_from_db()
    assert result.previous_quantity == Decimal("100")
    assert result.quantity == Decimal("125")
    assert policy_balance.reserved_quantity == Decimal("125")
    assert policy_balance.available_quantity == Decimal("875")
    assert OperationPricing.objects.filter(operation_id=operation.operation_id).count() == 2
    assert PolicyMovement.objects.filter(operation_id=operation.operation_id).count() == 2


def test_settled_buy_repricing_adjusts_policy_and_position_balances(
    client_customer: Customer,
    policy_balance: PolicyBalance,
    policy: Policy,
    operation_clock: FixedClock,
) -> None:
    operation = create(OperationType.BUY, Decimal("1000"), "buy")
    change_status(
        ChangeOperationStatusCommand(
            operation.operation_id,
            OperationAction.SETTLE.value,
            "settle-buy",
            Decimal("1000"),
            "USD",
            operation_clock.now(),
            "payment-buy",
        )
    )
    execute(
        RepriceOperationCommand(
            operation.operation_id, Decimal("8"), date(2026, 12, 4), "Preço corrigido"
        )
    )
    policy_balance.refresh_from_db()
    position = PositionBalance.objects.get(customer=client_customer, policy=policy)
    assert policy_balance.glina_quantity == Decimal("875")
    assert position.quantity == Decimal("125")
    assert PolicyMovement.objects.filter(operation_id=operation.operation_id).count() == 4
    assert PositionMovement.objects.filter(operation_id=operation.operation_id).count() == 2


def test_repricing_that_creates_negative_historical_balance_is_rejected(
    client_customer: Customer,
    policy_balance: PolicyBalance,
    policy: Policy,
    operation_clock: FixedClock,
) -> None:
    buy = create(OperationType.BUY, Decimal("10000"), "buy")
    change_status(
        ChangeOperationStatusCommand(
            buy.operation_id,
            OperationAction.SETTLE.value,
            "settle-buy",
            Decimal("10000"),
            "USD",
            operation_clock.now(),
            "payment-buy",
        )
    )
    operation_clock.advance(timedelta(hours=1))
    sell = create(OperationType.SELL, Decimal("5000"), "sell")
    change_status(
        ChangeOperationStatusCommand(
            sell.operation_id,
            OperationAction.SETTLE.value,
            "settle-sell",
            Decimal("5000"),
            "USD",
            operation_clock.now(),
            "payment-sell",
        )
    )
    with pytest.raises(DomainError) as error:
        execute(
            RepriceOperationCommand(
                buy.operation_id, Decimal("9"), date(2026, 12, 4), "Preço retroativo"
            )
        )
    assert error.value.code == "repricing_negative_balance"
    policy_balance.refresh_from_db()
    assert policy_balance.glina_quantity == Decimal("500")
    assert OperationPricing.objects.filter(operation_id=buy.operation_id).count() == 1


def test_failed_repricing_keeps_previous_pricing_and_balances_active(
    client_customer: Customer,
    policy_balance: PolicyBalance,
    operation_clock: FixedClock,
) -> None:
    operation = create(OperationType.BUY, Decimal("9000"), "buy")
    with pytest.raises(DomainError):
        execute(
            RepriceOperationCommand(
                operation.operation_id, Decimal("8"), date(2026, 12, 4), "Sem estoque"
            )
        )
    policy_balance.refresh_from_db()
    assert policy_balance.reserved_quantity == Decimal("900")
    assert OperationPricing.objects.filter(operation_id=operation.operation_id).count() == 1
