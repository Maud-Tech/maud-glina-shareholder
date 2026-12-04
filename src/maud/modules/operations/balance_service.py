"""Aplicação atômica dos efeitos nos saldos e gravação dos movimentos."""

from datetime import datetime
from decimal import Decimal
from uuid import UUID

from django.db.models import Max

from maud.modules.operations.domain.operation import BalanceEffect
from maud.modules.operations.models import (
    MovementPhase,
    Operation,
    OperationPricing,
    PolicyBalance,
    PolicyMovement,
    PositionBalance,
    PositionMovement,
)
from maud.shared.errors import DomainError

ZERO = Decimal(0)


def lock_policy_balance(policy_id: UUID) -> PolicyBalance:
    PolicyBalance.objects.get_or_create(policy_id=policy_id)
    return PolicyBalance.objects.select_for_update().get(policy_id=policy_id)


def lock_position_balance(customer_id: UUID, policy_id: UUID) -> PositionBalance:
    PositionBalance.objects.get_or_create(customer_id=customer_id, policy_id=policy_id)
    return PositionBalance.objects.select_for_update().get(
        customer_id=customer_id, policy_id=policy_id
    )


def apply_effect(
    policy_balance: PolicyBalance,
    position_balance: PositionBalance | None,
    effect: BalanceEffect,
    *,
    error_code: str,
) -> None:
    issued = policy_balance.issued_quantity + effect.issued_delta
    glina = policy_balance.glina_quantity + effect.glina_delta
    policy_reserved = policy_balance.reserved_quantity + effect.policy_reserved_delta
    policy_available = glina - policy_reserved
    if (
        issued < 0
        or glina < 0
        or policy_reserved < 0
        or policy_available < 0
        or glina > issued
        or policy_reserved > glina
    ):
        raise DomainError("Saldo insuficiente na apólice.", code=error_code)

    if effect.issued_delta != 0 or effect.glina_delta != 0 or effect.policy_reserved_delta != 0:
        policy_balance.issued_quantity = issued
        policy_balance.glina_quantity = glina
        policy_balance.reserved_quantity = policy_reserved
        policy_balance.available_quantity = policy_available
        policy_balance.version += 1
        policy_balance.save(
            update_fields=[
                "issued_quantity",
                "glina_quantity",
                "reserved_quantity",
                "available_quantity",
                "version",
                "updated_at",
            ]
        )

    if effect.position_delta == 0 and effect.position_reserved_delta == 0:
        return
    if position_balance is None:
        raise RuntimeError("Efeito de posição sem PositionBalance")
    quantity = position_balance.quantity + effect.position_delta
    reserved = position_balance.reserved_quantity + effect.position_reserved_delta
    available = quantity - reserved
    if quantity < 0 or reserved < 0 or available < 0 or reserved > quantity:
        raise DomainError("Posição insuficiente para a operação.", code=error_code)
    position_balance.quantity = quantity
    position_balance.reserved_quantity = reserved
    position_balance.available_quantity = available
    position_balance.version += 1
    position_balance.save(
        update_fields=[
            "quantity",
            "reserved_quantity",
            "available_quantity",
            "version",
            "updated_at",
        ]
    )


def next_policy_revision(operation: Operation, phase: str) -> int:
    maximum = PolicyMovement.objects.filter(operation=operation, phase=phase).aggregate(
        value=Max("revision")
    )["value"]
    return int(maximum or 0) + 1


def next_position_revision(operation: Operation, phase: str) -> int:
    maximum = PositionMovement.objects.filter(operation=operation, phase=phase).aggregate(
        value=Max("revision")
    )["value"]
    return int(maximum or 0) + 1


def record_effect(
    operation: Operation,
    pricing: OperationPricing,
    phase: MovementPhase,
    effect: BalanceEffect,
    *,
    effective_at: datetime,
    recorded_at: datetime,
) -> None:
    if effect.issued_delta != 0 or effect.glina_delta != 0 or effect.policy_reserved_delta != 0:
        PolicyMovement.objects.create(
            operation=operation,
            pricing=pricing,
            policy_id=operation.policy_id,
            phase=phase,
            revision=next_policy_revision(operation, phase),
            issued_delta=effect.issued_delta,
            glina_delta=effect.glina_delta,
            reserved_delta=effect.policy_reserved_delta,
            effective_at=effective_at,
            recorded_at=recorded_at,
        )
    if effect.position_delta != 0 or effect.position_reserved_delta != 0:
        PositionMovement.objects.create(
            operation=operation,
            pricing=pricing,
            customer_id=operation.customer_id,
            policy_id=operation.policy_id,
            phase=phase,
            revision=next_position_revision(operation, phase),
            quantity_delta=effect.position_delta,
            reserved_delta=effect.position_reserved_delta,
            effective_at=effective_at,
            recorded_at=recorded_at,
        )


def latest_pricing(operation: Operation) -> OperationPricing:
    return OperationPricing.objects.filter(operation=operation).latest("version")
