"""Liquidar ou cancelar uma operação reservada, uma única vez por chave idempotente."""

from dataclasses import dataclass
from datetime import datetime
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
    CustomerType,
    OperationAction,
    OperationStatus,
    OperationType,
    normalize_currency,
    release_effect,
    settlement_effect,
    truncate_amount,
)
from maud.modules.operations.features.change_operation_status.schemas import (
    OperationStatusResponse,
)
from maud.modules.operations.models import MovementPhase, Operation
from maud.shared import outbox
from maud.shared.clock import get_clock
from maud.shared.errors import ConflictError, DomainError, NotFoundError
from maud.shared.idempotency import run_idempotent


@dataclass(frozen=True)
class ChangeOperationStatusCommand:
    operation_id: UUID
    action: int
    idempotency_key: str
    paid_amount: Decimal | None = None
    currency: str | None = None
    paid_at: datetime | None = None
    payment_reference: str | None = None
    reason: str = ""


def execute(command: ChangeOperationStatusCommand) -> OperationStatusResponse:
    return run_idempotent(
        scope="operations.change_operation_status",
        key=command.idempotency_key,
        request={
            "operation_id": command.operation_id,
            "action": command.action,
            "paid_amount": command.paid_amount,
            "currency": command.currency,
            "paid_at": command.paid_at,
            "payment_reference": command.payment_reference,
            "reason": command.reason,
        },
        response_model=OperationStatusResponse,
        operation=lambda: change_status(command),
    )


@transaction.atomic
def change_status(command: ChangeOperationStatusCommand) -> OperationStatusResponse:
    # 1. Trava e valida a máquina de estados.
    try:
        action = OperationAction(command.action)
    except ValueError:
        raise DomainError("Ação de status inválida.", code="operation_action_invalid") from None
    operation = (
        Operation.objects.select_for_update()
        .select_related("customer", "policy")
        .filter(pk=command.operation_id)
        .first()
    )
    if operation is None:
        raise NotFoundError("Operação não encontrada.", code="operation_not_found")
    if operation.status != OperationStatus.RESERVED.value:
        raise ConflictError("A operação já está finalizada.", code="operation_already_final")

    now = get_clock().now()
    pricing = latest_pricing(operation)
    operation_type = OperationType(operation.operation_type)
    customer_type = CustomerType(operation.customer.customer_type)
    policy_balance = lock_policy_balance(operation.policy_id)

    # 2. Liquida ou libera a reserva.
    if action is OperationAction.SETTLE:
        paid_amount, currency, paid_at, payment_reference = validate_payment(operation, command)
        effect = settlement_effect(operation_type, customer_type, pricing.quantity)
        phase = MovementPhase.SETTLEMENT
        final_status = OperationStatus.SETTLED.value
        effective_at = paid_at
        reference_taken = (
            Operation.objects.filter(payment_reference=payment_reference)
            .exclude(pk=operation.pk)
            .exists()
        )
        if reference_taken:
            raise ConflictError(
                "Referência de pagamento já utilizada.", code="payment_reference_taken"
            )
    else:
        effect = release_effect(operation_type, customer_type, pricing.quantity)
        phase = MovementPhase.RELEASE
        final_status = OperationStatus.CANCELED.value
        effective_at = now

    position_balance = None
    if effect.position_delta != 0 or effect.position_reserved_delta != 0:
        position_balance = lock_position_balance(operation.customer_id, operation.policy_id)
    error_code = (
        "insufficient_position_balance"
        if position_balance is not None
        else "insufficient_policy_balance"
    )
    apply_effect(policy_balance, position_balance, effect, error_code=error_code)
    record_effect(
        operation,
        pricing,
        phase,
        effect,
        effective_at=effective_at,
        recorded_at=now,
    )

    # 3. Atualiza a projeção de estado da ordem.
    operation.status = final_status
    update_fields = ["status", "updated_at"]
    if action is OperationAction.SETTLE:
        operation.paid_amount = paid_amount
        operation.paid_currency = currency
        operation.paid_at = paid_at
        operation.payment_reference = payment_reference
        operation.settlement_date = paid_at.date()
        update_fields.extend(
            [
                "paid_amount",
                "paid_currency",
                "paid_at",
                "payment_reference",
                "settlement_date",
            ]
        )
    else:
        operation.cancellation_reason = command.reason.strip()
        update_fields.append("cancellation_reason")
    operation.save(update_fields=update_fields)

    # 4. Publica o fato.
    event_suffix = "settled" if final_status == OperationStatus.SETTLED.value else "canceled"
    outbox.publish(
        f"operations.operation_{event_suffix}",
        aggregate_type="operation",
        aggregate_id=str(operation.id),
        payload={"operation_id": str(operation.id), "status": final_status},
    )
    if final_status == OperationStatus.SETTLED.value and operation_type in {
        OperationType.CONTRIBUTION,
        OperationType.REDEMPTION,
    }:
        outbox.publish(
            "management.capital_movement_settled",
            aggregate_type="operation",
            aggregate_id=str(operation.id),
            payload={
                "operation_id": str(operation.id),
                "product_code": operation.policy.product_code,
                "operation_type": operation_type.name,
                "paid_amount": str(paid_amount),
                "currency": currency,
                "paid_at": paid_at.isoformat(),
                "payment_reference": payment_reference,
            },
            deliver_immediately=True,
        )
    return OperationStatusResponse(operation_id=operation.id, status=final_status)


def validate_payment(
    operation: Operation, command: ChangeOperationStatusCommand
) -> tuple[Decimal, str, datetime, str]:
    if command.paid_amount is None:
        raise DomainError("Valor pago é obrigatório.", code="payment_amount_required")
    paid_amount = truncate_amount(command.paid_amount)
    if paid_amount != operation.total_amount:
        raise DomainError("Valor pago divergente.", code="payment_amount_mismatch")
    if command.currency is None:
        raise DomainError("Moeda do pagamento é obrigatória.", code="payment_currency_required")
    currency = normalize_currency(command.currency)
    if currency != operation.currency:
        raise DomainError("Moeda do pagamento divergente.", code="payment_currency_mismatch")
    if command.paid_at is None:
        raise DomainError("Data do pagamento é obrigatória.", code="payment_date_required")
    if command.paid_at.date() < operation.trade_date:
        raise DomainError("Pagamento não pode anteceder a operação.", code="payment_date_invalid")
    reference = (command.payment_reference or "").strip()
    if not reference:
        raise DomainError(
            "Referência do pagamento é obrigatória.", code="payment_reference_required"
        )
    if len(reference) > 255:
        raise DomainError(
            "Referência do pagamento excede 255 caracteres.",
            code="payment_reference_invalid",
        )
    return paid_amount, currency, command.paid_at, reference
