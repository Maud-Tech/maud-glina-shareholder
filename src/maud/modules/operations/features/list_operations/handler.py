"""Listar operações completas por período econômico e filtros opcionais.

Consulta somente leitura. O período é inclusivo sobre `trade_date`, limitado a 366 dias. Cada
operação retorna todas as versões de precificação, em ordem crescente; a última é a vigente.
"""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from django.db.models import Prefetch

from maud.modules.operations.features.list_operations.schemas import (
    OperationListItem,
    OperationPricingItem,
    OperationStatusFilter,
)
from maud.modules.operations.models import Operation, OperationPricing

MAX_DATE_RANGE_DAYS = 366


class OperationQueryError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


@dataclass(frozen=True)
class ListOperationsQuery:
    start_date: date
    end_date: date
    customer_external_reference: str | None = None
    product_code: str | None = None
    status: OperationStatusFilter | None = None


def execute(query: ListOperationsQuery) -> list[OperationListItem]:
    _validate_date_range(query.start_date, query.end_date)
    operations = (
        Operation.objects.select_related("customer", "policy")
        .prefetch_related(
            Prefetch("pricings", queryset=OperationPricing.objects.order_by("version"))
        )
        .filter(trade_date__range=(query.start_date, query.end_date))
        .order_by("-trade_date", "-created_at", "id")
    )
    if query.customer_external_reference:
        operations = operations.filter(
            customer__external_reference=query.customer_external_reference.strip()
        )
    if query.product_code:
        operations = operations.filter(policy__product_code=query.product_code.strip())
    if query.status:
        operations = operations.filter(status=query.status)
    return [_to_item(operation) for operation in operations]


def _validate_date_range(start_date: date, end_date: date) -> None:
    if start_date > end_date:
        raise OperationQueryError(
            "invalid_date_range",
            "A data inicial deve ser anterior ou igual à data final.",
        )
    if (end_date - start_date).days >= MAX_DATE_RANGE_DAYS:
        raise OperationQueryError(
            "date_range_too_large",
            "O período máximo da consulta é de 366 dias, incluindo as duas datas.",
        )


def _to_item(operation: Operation) -> OperationListItem:
    return OperationListItem(
        operation_id=operation.id,
        operation_type=operation.operation_type,
        customer_id=operation.customer_id,
        customer_type=operation.customer.customer_type,
        customer_external_reference=operation.customer.external_reference,
        policy_id=operation.policy.management_policy_id,
        product_code=operation.policy.product_code,
        policy_name=operation.policy.name,
        status=operation.status,
        total_amount=_decimal(operation.total_amount, 2),
        currency=operation.currency,
        reserved_until=operation.reserved_until,
        trade_date=operation.trade_date,
        settlement_date=operation.settlement_date,
        paid_amount=_optional_decimal(operation.paid_amount, 2),
        paid_currency=operation.paid_currency,
        paid_at=operation.paid_at,
        payment_reference=operation.payment_reference,
        cancellation_reason=operation.cancellation_reason,
        pricing_versions=[_pricing_item(pricing) for pricing in operation.pricings.all()],
        created_at=operation.created_at,
        updated_at=operation.updated_at,
    )


def _pricing_item(pricing: OperationPricing) -> OperationPricingItem:
    return OperationPricingItem(
        pricing_id=pricing.id,
        version=pricing.version,
        unit_price=_decimal(pricing.unit_price, 12),
        price_reference_date=pricing.price_reference_date,
        quantity=_decimal(pricing.quantity, 8),
        rounding_residual=_decimal(pricing.rounding_residual, 12),
        price_status=pricing.price_status,
        is_default_price=pricing.is_default,
        reason=pricing.reason,
        created_at=pricing.created_at,
        updated_at=pricing.updated_at,
    )


def _optional_decimal(value: Decimal | None, places: int) -> str | None:
    return None if value is None else _decimal(value, places)


def _decimal(value: Decimal, places: int) -> str:
    return f"{value:.{places}f}"
