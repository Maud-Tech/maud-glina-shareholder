"""Criar nova precificação e revisar os movimentos sem apagar o histórico."""

from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from django.db import transaction

from maud.modules.operations.balance_service import (
    apply_effect,
    latest_pricing,
    lock_policy_balance,
    lock_position_balance,
    record_effect,
)
from maud.modules.operations.domain.operation import (
    BalanceEffect,
    CustomerType,
    OperationStatus,
    OperationType,
    calculate_pricing,
    release_effect,
    reservation_effect,
    settlement_effect,
)
from maud.modules.operations.features.reprice_operation.schemas import RepriceOperationResponse
from maud.modules.operations.models import (
    MovementPhase,
    Operation,
    OperationPricing,
    PolicyBalance,
    PolicyMovement,
    PositionBalance,
    PositionMovement,
)
from maud.modules.operations.ports import PolicyPriceStatus
from maud.shared import outbox
from maud.shared.clock import get_clock
from maud.shared.errors import DomainError, NotFoundError


@dataclass(frozen=True)
class RepriceOperationCommand:
    operation_id: UUID
    unit_price: Decimal
    price_reference_date: date
    reason: str
    price_status: PolicyPriceStatus = PolicyPriceStatus.FINAL
    is_default: bool = False


@transaction.atomic
def execute(command: RepriceOperationCommand) -> RepriceOperationResponse:
    # 1. Trava a operação e calcula a nova versão.
    operation = (
        Operation.objects.select_for_update()
        .select_related("customer")
        .filter(pk=command.operation_id)
        .first()
    )
    if operation is None:
        raise NotFoundError("Operação não encontrada.", code="operation_not_found")
    old_pricing = latest_pricing(operation)
    calculation = calculate_pricing(operation.total_amount, command.unit_price)
    pricing = OperationPricing.objects.create(
        operation=operation,
        version=old_pricing.version + 1,
        unit_price=calculation.unit_price,
        price_reference_date=command.price_reference_date,
        quantity=calculation.quantity,
        rounding_residual=calculation.rounding_residual,
        price_status=command.price_status.value,
        is_default=command.is_default,
        reason=command.reason.strip(),
    )

    # 2. Revisa cada fase que contribui para o estado atual.
    operation_type = OperationType(operation.operation_type)
    customer_type = CustomerType(operation.customer.customer_type)
    old_effects = effects_for_status(
        operation_type, customer_type, OperationStatus(operation.status), old_pricing.quantity
    )
    new_effects = effects_for_status(
        operation_type, customer_type, OperationStatus(operation.status), pricing.quantity
    )
    difference = subtract_effects(sum_effects(new_effects), sum_effects(old_effects))

    policy_balance = lock_policy_balance(operation.policy_id)
    position_balance = None
    if difference.position_delta != 0 or difference.position_reserved_delta != 0:
        position_balance = lock_position_balance(operation.customer_id, operation.policy_id)
    apply_effect(
        policy_balance,
        position_balance,
        difference,
        error_code="repricing_negative_balance",
    )

    now = get_clock().now()
    for phase, effect in new_effects.items():
        effective_at = phase_effective_at(operation, phase)
        record_effect(
            operation,
            pricing,
            phase,
            effect,
            effective_at=effective_at,
            recorded_at=now,
        )

    # 3. Repassa a linha temporal vigente; nenhuma quantidade pode ficar negativa.
    validate_policy_history(policy_balance)
    if position_balance is not None:
        validate_position_history(position_balance)

    # 4. Publica o fato.
    outbox.publish(
        "operations.operation_repriced",
        aggregate_type="operation",
        aggregate_id=str(operation.id),
        payload={
            "operation_id": str(operation.id),
            "pricing_version": pricing.version,
            "previous_quantity": str(old_pricing.quantity),
            "quantity": str(pricing.quantity),
        },
    )
    return RepriceOperationResponse(
        operation_id=operation.id,
        pricing_version=pricing.version,
        previous_quantity=old_pricing.quantity,
        quantity=pricing.quantity,
    )


def effects_for_status(
    operation_type: OperationType,
    customer_type: CustomerType,
    status: OperationStatus,
    quantity: Decimal,
) -> dict[MovementPhase, BalanceEffect]:
    effects: dict[MovementPhase, BalanceEffect] = {}
    reservation = reservation_effect(operation_type, customer_type, quantity)
    if has_effect(reservation):
        effects[MovementPhase.RESERVATION] = reservation
    if status is OperationStatus.SETTLED:
        effects[MovementPhase.SETTLEMENT] = settlement_effect(
            operation_type, customer_type, quantity
        )
    elif status in {OperationStatus.CANCELED, OperationStatus.EXPIRED} and has_effect(reservation):
        effects[MovementPhase.RELEASE] = release_effect(operation_type, customer_type, quantity)
    return effects


def has_effect(effect: BalanceEffect) -> bool:
    return any(
        value != 0
        for value in (
            effect.issued_delta,
            effect.glina_delta,
            effect.policy_reserved_delta,
            effect.position_delta,
            effect.position_reserved_delta,
        )
    )


def sum_effects(effects: dict[MovementPhase, BalanceEffect]) -> BalanceEffect:
    total = BalanceEffect()
    for effect in effects.values():
        total = add_effects(total, effect)
    return total


def add_effects(left: BalanceEffect, right: BalanceEffect) -> BalanceEffect:
    return BalanceEffect(
        issued_delta=left.issued_delta + right.issued_delta,
        glina_delta=left.glina_delta + right.glina_delta,
        policy_reserved_delta=left.policy_reserved_delta + right.policy_reserved_delta,
        position_delta=left.position_delta + right.position_delta,
        position_reserved_delta=left.position_reserved_delta + right.position_reserved_delta,
    )


def subtract_effects(left: BalanceEffect, right: BalanceEffect) -> BalanceEffect:
    return BalanceEffect(
        issued_delta=left.issued_delta - right.issued_delta,
        glina_delta=left.glina_delta - right.glina_delta,
        policy_reserved_delta=left.policy_reserved_delta - right.policy_reserved_delta,
        position_delta=left.position_delta - right.position_delta,
        position_reserved_delta=left.position_reserved_delta - right.position_reserved_delta,
    )


def phase_effective_at(operation: Operation, phase: MovementPhase) -> datetime:
    policy_time = (
        PolicyMovement.objects.filter(operation=operation, phase=phase)
        .order_by("-revision")
        .values_list("effective_at", flat=True)
        .first()
    )
    position_time = (
        PositionMovement.objects.filter(operation=operation, phase=phase)
        .order_by("-revision")
        .values_list("effective_at", flat=True)
        .first()
    )
    return policy_time or position_time or operation.created_at


def current_policy_movements(policy_id: UUID) -> list[PolicyMovement]:
    current: dict[tuple[UUID, str], PolicyMovement] = {}
    for movement in PolicyMovement.objects.filter(policy_id=policy_id):
        key = (movement.operation_id, movement.phase)
        previous = current.get(key)
        if previous is None or movement.revision > previous.revision:
            current[key] = movement
    return sorted(current.values(), key=movement_order)


def current_position_movements(customer_id: UUID, policy_id: UUID) -> list[PositionMovement]:
    current: dict[tuple[UUID, str], PositionMovement] = {}
    for movement in PositionMovement.objects.filter(customer_id=customer_id, policy_id=policy_id):
        key = (movement.operation_id, movement.phase)
        previous = current.get(key)
        if previous is None or movement.revision > previous.revision:
            current[key] = movement
    return sorted(current.values(), key=movement_order)


def movement_order(
    item: PolicyMovement | PositionMovement,
) -> tuple[datetime, datetime, int, UUID]:
    phase_order = {
        MovementPhase.RESERVATION: 0,
        MovementPhase.SETTLEMENT: 1,
        MovementPhase.RELEASE: 1,
    }
    return (item.effective_at, item.recorded_at, phase_order[MovementPhase(item.phase)], item.id)


def validate_policy_history(balance: PolicyBalance) -> None:
    movements = current_policy_movements(balance.policy_id)
    issued = balance.issued_quantity - sum(item.issued_delta for item in movements)
    glina = balance.glina_quantity - sum(item.glina_delta for item in movements)
    reserved = balance.reserved_quantity - sum(item.reserved_delta for item in movements)
    validate_policy_values(issued, glina, reserved)
    for movement in movements:
        issued += movement.issued_delta
        glina += movement.glina_delta
        reserved += movement.reserved_delta
        validate_policy_values(issued, glina, reserved)


def validate_policy_values(issued: Decimal, glina: Decimal, reserved: Decimal) -> None:
    if (
        issued < 0
        or glina < 0
        or reserved < 0
        or glina > issued
        or reserved > glina
        or glina - reserved < 0
    ):
        raise DomainError(
            "A reprecificação deixa o saldo histórico negativo.",
            code="repricing_negative_balance",
        )


def validate_position_history(balance: PositionBalance) -> None:
    movements = current_position_movements(balance.customer_id, balance.policy_id)
    quantity = balance.quantity - sum(item.quantity_delta for item in movements)
    reserved = balance.reserved_quantity - sum(item.reserved_delta for item in movements)
    validate_position_values(quantity, reserved)
    for movement in movements:
        quantity += movement.quantity_delta
        reserved += movement.reserved_delta
        validate_position_values(quantity, reserved)


def validate_position_values(quantity: Decimal, reserved: Decimal) -> None:
    if quantity < 0 or reserved < 0 or reserved > quantity or quantity - reserved < 0:
        raise DomainError(
            "A reprecificação deixa a posição histórica negativa.",
            code="repricing_negative_balance",
        )
