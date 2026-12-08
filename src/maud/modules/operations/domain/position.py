"""Posição de um cliente numa apólice no fim de cada dia, a partir dos movimentos. Funções puras.

Os movimentos somam: cada um carrega só a diferença (a reprecificação grava a diferença com a data
original). A posição no fim do dia D é a soma dos movimentos com `effective_at` antes da meia-noite
(UTC) que abre o dia seguinte.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal, localcontext

# Quantidade (até 28 dígitos) vezes preço (até 30): o produto exato cabe com folga em 60 dígitos.
_EXACT_PRECISION = 60


@dataclass(frozen=True, slots=True)
class MovementDelta:
    effective_at: datetime
    quantity_delta: Decimal
    reserved_delta: Decimal


@dataclass(frozen=True, slots=True)
class DailyQuantity:
    position_date: date
    quantity: Decimal
    reserved_quantity: Decimal
    available_quantity: Decimal


def end_of_day(day: date) -> datetime:
    """O instante em que o dia acaba: meia-noite (UTC) do dia seguinte, exclusiva."""
    return datetime.combine(day + timedelta(days=1), time.min, tzinfo=UTC)


def daily_quantities(
    movements: Sequence[MovementDelta], start_date: date, end_date: date
) -> list[DailyQuantity]:
    """Uma linha por dia do período (inclusivo), com zero quando não há nada."""
    ordered = sorted(movements, key=lambda movement: movement.effective_at)
    quantity = reserved = Decimal(0)
    index = 0
    result = []
    day = start_date
    while day <= end_date:
        cutoff = end_of_day(day)
        while index < len(ordered) and ordered[index].effective_at < cutoff:
            quantity += ordered[index].quantity_delta
            reserved += ordered[index].reserved_delta
            index += 1
        result.append(DailyQuantity(day, quantity, reserved, quantity - reserved))
        day += timedelta(days=1)
    return result


def market_value(quantity: Decimal, unit_price: Decimal) -> Decimal:
    """Quantidade vezes preço, exato: sem arredondar nem truncar."""
    with localcontext() as context:
        context.prec = _EXACT_PRECISION
        return quantity * unit_price
