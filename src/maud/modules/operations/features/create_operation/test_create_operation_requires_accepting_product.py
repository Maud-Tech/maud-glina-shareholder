"""Criar operação só em produto que a gestão diz aceitar operações, conferido a cada vez."""

from decimal import Decimal
from typing import Any

import pytest

from maud.modules.operations.conftest import StaticPriceReader
from maud.modules.operations.domain.operation import CustomerType, OperationType
from maud.modules.operations.features.create_operation.handler import (
    CreateOperationCommand,
    execute,
)
from maud.modules.operations.models import (
    Operation,
    OperationPricing,
    PolicyBalance,
    PolicyMovement,
)
from maud.modules.policies.ports import PolicySource
from maud.shared.clock import FixedClock
from maud.shared.errors import DomainError
from maud.shared.models import IdempotencyRecord

pytestmark = pytest.mark.django_db


class ManagementAnswer:
    def __init__(self, policy: Any, *, accepts: bool, blockers: tuple[str, ...] = ()) -> None:
        self.policy = policy
        self.accepts = accepts
        self.blockers = blockers
        self.calls = 0

    def get_by_product_code(self, product_code: str) -> PolicySource:
        self.calls += 1
        return PolicySource(
            self.policy.management_policy_id,
            self.policy.product_code,
            self.policy.name,
            self.policy.currency,
            accepts_operations=self.accepts,
            operation_blockers=self.blockers,
        )


def buy(key: str = "operation-1") -> CreateOperationCommand:
    return CreateOperationCommand(
        CustomerType.CLIENT,
        "glina-cus-000123",
        "202612000001",
        OperationType.BUY,
        Decimal("1000"),
        "USD",
        key,
    )


def test_operation_on_product_not_accepting_operations_writes_nothing(
    client_customer: Any,
    policy: Any,
    policy_balance: PolicyBalance,
    operation_clock: FixedClock,
) -> None:
    """Produto inativo na gestão: recusa, sem operação, reserva, movimento nem chave gravada."""
    management = ManagementAnswer(policy, accepts=False, blockers=("product_not_active",))

    with pytest.raises(DomainError) as error:
        execute(buy(), StaticPriceReader(Decimal("10")), management)

    assert error.value.code == "policy_not_accepting_operations"
    policy_balance.refresh_from_db()
    assert policy_balance.reserved_quantity == Decimal("0")
    assert not Operation.objects.exists()
    assert not OperationPricing.objects.exists()
    assert not PolicyMovement.objects.exists()
    assert not IdempotencyRecord.objects.exists()


def test_repeated_request_with_same_key_returns_first_answer_without_asking_again(
    client_customer: Any,
    policy: Any,
    policy_balance: PolicyBalance,
    operation_clock: FixedClock,
) -> None:
    """Repetir o pedido devolve a primeira resposta, mesmo que o produto tenha parado depois."""
    management = ManagementAnswer(policy, accepts=True)
    first = execute(buy(), StaticPriceReader(Decimal("10")), management)

    management.accepts = False
    second = execute(buy(), StaticPriceReader(Decimal("10")), management)

    assert second.operation_id == first.operation_id
    assert management.calls == 1
