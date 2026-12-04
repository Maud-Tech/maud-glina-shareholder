"""Regras puras das operações, seus participantes e efeitos nos saldos."""

from dataclasses import dataclass
from decimal import ROUND_DOWN, Decimal
from enum import IntEnum, StrEnum

from maud.shared.errors import DomainError
from maud.shared.shares import Shares

MONEY_QUANTUM = Decimal("0.01")
PRICE_QUANTUM = Decimal("0.000000000001")
RESIDUAL_QUANTUM = Decimal("0.000000000001")


class OperationType(IntEnum):
    CONTRIBUTION = 0
    REDEMPTION = 1
    BUY = 2
    SELL = 3


class OperationAction(IntEnum):
    CANCEL = 0
    SETTLE = 1


class OperationStatus(StrEnum):
    RESERVED = "RESERVED"
    CANCELED = "CANCELED"
    SETTLED = "SETTLED"
    EXPIRED = "EXPIRED"


class CustomerType(StrEnum):
    CLIENT = "CLIENT"
    GLINA = "GLINA"


@dataclass(frozen=True, slots=True)
class PricingCalculation:
    amount: Decimal
    unit_price: Decimal
    quantity: Decimal
    rounding_residual: Decimal


@dataclass(frozen=True, slots=True)
class BalanceEffect:
    issued_delta: Decimal = Decimal(0)
    glina_delta: Decimal = Decimal(0)
    policy_reserved_delta: Decimal = Decimal(0)
    position_delta: Decimal = Decimal(0)
    position_reserved_delta: Decimal = Decimal(0)


def truncate_amount(value: Decimal) -> Decimal:
    if not value.is_finite() or value <= 0:
        raise DomainError("O valor financeiro deve ser positivo.", code="operation_amount_invalid")
    amount = value.quantize(MONEY_QUANTUM, rounding=ROUND_DOWN)
    if amount <= 0:
        raise DomainError("O valor financeiro deve ser positivo.", code="operation_amount_invalid")
    return amount


def normalize_currency(value: str) -> str:
    currency = value.strip().upper()
    if len(currency) != 3 or not currency.isalpha() or not currency.isascii():
        raise DomainError("A moeda deve ter três letras.", code="operation_currency_invalid")
    return currency


def calculate_pricing(amount: Decimal, unit_price: Decimal) -> PricingCalculation:
    clean_amount = truncate_amount(amount)
    if not unit_price.is_finite() or unit_price <= 0:
        raise DomainError("Preço indisponível para a apólice.", code="price_unavailable")
    price = unit_price.quantize(PRICE_QUANTUM, rounding=ROUND_DOWN)
    if price <= 0:
        raise DomainError("Preço indisponível para a apólice.", code="price_unavailable")
    quantity = Shares.truncate(clean_amount / price).value
    if quantity <= 0:
        raise DomainError("O valor não compra nenhuma cota.", code="operation_quantity_zero")
    residual = (clean_amount - quantity * price).quantize(RESIDUAL_QUANTUM, rounding=ROUND_DOWN)
    return PricingCalculation(clean_amount, price, quantity, residual)


def validate_party(
    operation_type: OperationType,
    customer_type: CustomerType,
    external_reference: str | None,
) -> None:
    if customer_type is CustomerType.CLIENT and not (external_reference or "").strip():
        raise DomainError("Cliente exige referência externa.", code="customer_reference_required")
    if customer_type is CustomerType.GLINA and external_reference is not None:
        raise DomainError("A Glina não usa referência externa.", code="glina_reference_not_allowed")
    if operation_type is OperationType.CONTRIBUTION and customer_type is not CustomerType.GLINA:
        raise DomainError("Somente a Glina pode aportar.", code="contribution_requires_glina")
    if operation_type in {OperationType.BUY, OperationType.SELL} and (
        customer_type is not CustomerType.CLIENT
    ):
        raise DomainError("A Glina não pode comprar ou vender.", code="trading_requires_client")


def reservation_effect(
    operation_type: OperationType, customer_type: CustomerType, quantity: Decimal
) -> BalanceEffect:
    if operation_type is OperationType.BUY:
        return BalanceEffect(policy_reserved_delta=quantity)
    if operation_type is OperationType.SELL:
        return BalanceEffect(position_reserved_delta=quantity)
    if operation_type is OperationType.REDEMPTION:
        if customer_type is CustomerType.GLINA:
            return BalanceEffect(policy_reserved_delta=quantity)
        return BalanceEffect(position_reserved_delta=quantity)
    return BalanceEffect()


def settlement_effect(
    operation_type: OperationType, customer_type: CustomerType, quantity: Decimal
) -> BalanceEffect:
    if operation_type is OperationType.CONTRIBUTION:
        return BalanceEffect(issued_delta=quantity, glina_delta=quantity)
    if operation_type is OperationType.BUY:
        return BalanceEffect(
            glina_delta=-quantity,
            policy_reserved_delta=-quantity,
            position_delta=quantity,
        )
    if operation_type is OperationType.SELL:
        return BalanceEffect(
            glina_delta=quantity,
            position_delta=-quantity,
            position_reserved_delta=-quantity,
        )
    if customer_type is CustomerType.GLINA:
        return BalanceEffect(
            issued_delta=-quantity,
            glina_delta=-quantity,
            policy_reserved_delta=-quantity,
        )
    return BalanceEffect(
        issued_delta=-quantity,
        position_delta=-quantity,
        position_reserved_delta=-quantity,
    )


def release_effect(
    operation_type: OperationType, customer_type: CustomerType, quantity: Decimal
) -> BalanceEffect:
    reserved = reservation_effect(operation_type, customer_type, quantity)
    return BalanceEffect(
        policy_reserved_delta=-reserved.policy_reserved_delta,
        position_reserved_delta=-reserved.position_reserved_delta,
    )
