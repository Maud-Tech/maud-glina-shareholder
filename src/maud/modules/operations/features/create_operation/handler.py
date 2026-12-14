"""Criar uma operação reservada com preço lido da gestão.

Idempotente por `Idempotency-Key`. Compra reserva estoque da Glina; venda e resgate do cliente
reservam posição; resgate da Glina reserva estoque. Aporte não altera saldo antes da liquidação.

Antes de tudo confere na gestão, na hora, se o produto aceita operações (sem cache): produto
inativo, encerrado ou com apólice vencida recusa com 422 policy_not_accepting_operations; gestão
sem resposta recusa com 422 policy_status_unavailable. Liquidar e cancelar não passam por isso.
"""

from dataclasses import dataclass
from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.db import transaction

from maud.modules.customers.api import get_customer
from maud.modules.operations.balance_service import (
    apply_effect,
    lock_policy_balance,
    lock_position_balance,
    record_effect,
)
from maud.modules.operations.domain.operation import (
    CustomerType,
    OperationType,
    calculate_pricing,
    normalize_currency,
    reservation_effect,
    validate_party,
)
from maud.modules.operations.features.create_operation.schemas import OperationResponse
from maud.modules.operations.models import MovementPhase, Operation, OperationPricing
from maud.modules.operations.ports import PriceReader, PriceReadError, get_price_reader
from maud.modules.policies.api import PolicyReader, get_policy_accepting_operations
from maud.shared import outbox
from maud.shared.clock import get_clock
from maud.shared.errors import DomainError
from maud.shared.idempotency import run_idempotent


@dataclass(frozen=True)
class CreateOperationCommand:
    customer_type: CustomerType
    customer_external_reference: str | None
    product_code: str
    operation_type: OperationType
    amount: Decimal
    currency: str
    idempotency_key: str


def execute(
    command: CreateOperationCommand,
    price_reader: PriceReader | None = None,
    policy_reader: PolicyReader | None = None,
) -> OperationResponse:
    return run_idempotent(
        scope="operations.create_operation",
        key=command.idempotency_key,
        request={
            "customer_type": command.customer_type.value,
            "customer_external_reference": command.customer_external_reference,
            "product_code": command.product_code,
            "operation_type": command.operation_type.value,
            "amount": command.amount,
            "currency": command.currency,
        },
        response_model=OperationResponse,
        operation=lambda: create_operation(
            command, price_reader or get_price_reader(), policy_reader
        ),
    )


@transaction.atomic
def create_operation(
    command: CreateOperationCommand,
    price_reader: PriceReader,
    policy_reader: PolicyReader | None = None,
) -> OperationResponse:
    # 1. Valida participante, moeda e cadastros.
    validate_party(
        command.operation_type,
        command.customer_type,
        command.customer_external_reference,
    )
    currency = normalize_currency(command.currency)
    customer = get_customer(command.customer_type.value, command.customer_external_reference)
    # Status do produto vem da gestão, na hora e sem cache: nunca operar em produto bloqueado.
    policy = get_policy_accepting_operations(command.product_code, policy_reader)
    if currency != policy.currency:
        raise DomainError("Moeda diferente da apólice.", code="operation_currency_mismatch")

    # 2. Lê o preço e calcula a quantidade truncada.
    now = get_clock().now()
    try:
        quote = price_reader.get_price(
            product_code=policy.product_code, currency=currency, on=now.date()
        )
    except PriceReadError as error:
        raise DomainError("Preço indisponível para a apólice.", code="price_unavailable") from error
    if normalize_currency(quote.currency) != currency:
        raise DomainError("Moeda do preço divergente.", code="price_currency_mismatch")
    pricing_data = calculate_pricing(command.amount, quote.unit_price)

    # 3. Grava ordem e primeira precificação.
    reserved_until = None
    if command.operation_type is OperationType.BUY:
        reserved_until = now + timedelta(days=settings.BUY_RESERVATION_DAYS)
    operation = Operation.objects.create(
        operation_type=command.operation_type.value,
        customer_id=customer.id,
        policy_id=policy.id,
        total_amount=pricing_data.amount,
        currency=currency,
        reserved_until=reserved_until,
        trade_date=now.date(),
    )
    pricing = OperationPricing.objects.create(
        operation=operation,
        version=1,
        unit_price=pricing_data.unit_price,
        price_reference_date=quote.reference_date,
        quantity=pricing_data.quantity,
        rounding_residual=pricing_data.rounding_residual,
        price_status=quote.status.value,
        is_default=quote.is_default,
    )

    # 4. Reserva o saldo disputado com lock.
    effect = reservation_effect(
        command.operation_type, command.customer_type, pricing_data.quantity
    )
    if effect.policy_reserved_delta != 0 or effect.position_reserved_delta != 0:
        policy_balance = lock_policy_balance(policy.id)
        position_balance = None
        error_code = "insufficient_policy_balance"
        if effect.position_reserved_delta != 0:
            position_balance = lock_position_balance(customer.id, policy.id)
            error_code = "insufficient_position_balance"
        apply_effect(policy_balance, position_balance, effect, error_code=error_code)
        record_effect(
            operation,
            pricing,
            MovementPhase.RESERVATION,
            effect,
            effective_at=now,
            recorded_at=now,
        )

    # 5. Publica o fato na mesma transação.
    outbox.publish(
        "operations.operation_reserved",
        aggregate_type="operation",
        aggregate_id=str(operation.id),
        payload={
            "operation_id": str(operation.id),
            "product_code": policy.product_code,
            "quantity": str(pricing.quantity),
        },
    )
    return OperationResponse(
        operation_id=operation.id,
        status=operation.status,
        quantity=pricing.quantity,
        unit_price=pricing.unit_price,
        price_reference_date=pricing.price_reference_date,
        price_status=pricing.price_status,
        is_default_price=pricing.is_default,
        reserved_until=operation.reserved_until,
    )
