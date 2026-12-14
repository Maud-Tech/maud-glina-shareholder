"""Liquidar e cancelar operação que já existe não dependem do status do produto na gestão."""

from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

import pytest

from maud.modules.operations.conftest import StaticPriceReader
from maud.modules.operations.domain.operation import (
    CustomerType,
    OperationAction,
    OperationType,
)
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
from maud.modules.operations.models import PolicyBalance
from maud.modules.policies.api import configure_policy_reader
from maud.modules.policies.ports import PolicySource
from maud.shared.clock import FixedClock

pytestmark = pytest.mark.django_db


class ManagementThatMustNotBeAsked:
    def get_by_product_code(self, product_code: str) -> PolicySource:
        raise AssertionError("liquidar ou cancelar não pode consultar a gestão")


def buy(key: str) -> Any:
    return create_operation(
        CreateOperationCommand(
            CustomerType.CLIENT,
            "glina-cus-000123",
            "202612000001",
            OperationType.BUY,
            Decimal("1000"),
            "USD",
            key,
        ),
        StaticPriceReader(Decimal("10")),
    )


def test_settlement_and_cancel_do_not_ask_management(
    client_customer: Any,
    policy_balance: PolicyBalance,
    operation_clock: FixedClock,
) -> None:
    to_settle = buy("create-1")
    to_cancel = buy("create-2")
    configure_policy_reader(ManagementThatMustNotBeAsked())

    settled = change_status(
        ChangeOperationStatusCommand(
            operation_id=to_settle.operation_id,
            action=OperationAction.SETTLE.value,
            idempotency_key="settle-1",
            paid_amount=Decimal("1000"),
            currency="USD",
            paid_at=datetime(2026, 12, 5, 12, tzinfo=UTC),
            payment_reference="payment-1",
        )
    )
    canceled = change_status(
        ChangeOperationStatusCommand(
            operation_id=to_cancel.operation_id,
            action=OperationAction.CANCEL.value,
            idempotency_key="cancel-1",
            reason="Cliente desistiu",
        )
    )

    assert (settled.status, canceled.status) == ("SETTLED", "CANCELED")
