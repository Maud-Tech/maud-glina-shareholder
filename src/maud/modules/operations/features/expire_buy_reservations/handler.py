"""Expira compras cujo prazo corrido terminou e devolve o estoque reservado."""

from uuid import UUID

from django.db import transaction

from maud.modules.operations.balance_service import (
    apply_effect,
    latest_pricing,
    lock_policy_balance,
    record_effect,
)
from maud.modules.operations.domain.operation import (
    CustomerType,
    OperationStatus,
    OperationType,
    release_effect,
)
from maud.modules.operations.models import MovementPhase, Operation
from maud.shared import outbox
from maud.shared.clock import get_clock


def execute(limit: int = 100) -> int:
    now = get_clock().now()
    operation_ids = list(
        Operation.objects.filter(
            operation_type=OperationType.BUY.value,
            status=OperationStatus.RESERVED.value,
            reserved_until__lte=now,
        )
        .order_by("reserved_until")
        .values_list("id", flat=True)[:limit]
    )
    expired = 0
    for operation_id in operation_ids:
        if expire_one(operation_id):
            expired += 1
    return expired


@transaction.atomic
def expire_one(operation_id: UUID) -> bool:
    now = get_clock().now()
    operation = (
        Operation.objects.select_for_update()
        .filter(
            pk=operation_id,
            operation_type=OperationType.BUY.value,
            status=OperationStatus.RESERVED.value,
            reserved_until__lte=now,
        )
        .first()
    )
    if operation is None:
        return False
    pricing = latest_pricing(operation)
    effect = release_effect(OperationType.BUY, CustomerType.CLIENT, pricing.quantity)
    balance = lock_policy_balance(operation.policy_id)
    apply_effect(balance, None, effect, error_code="insufficient_policy_balance")
    record_effect(
        operation,
        pricing,
        MovementPhase.RELEASE,
        effect,
        effective_at=now,
        recorded_at=now,
    )
    operation.status = OperationStatus.EXPIRED.value
    operation.save(update_fields=["status", "updated_at"])
    outbox.publish(
        "operations.operation_expired",
        aggregate_type="operation",
        aggregate_id=str(operation.id),
        payload={"operation_id": str(operation.id), "status": operation.status},
    )
    return True
