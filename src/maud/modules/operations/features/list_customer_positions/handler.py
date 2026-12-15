"""Posição de um cliente por período: uma linha por dia e por apólice, com preço e valor.

Consulta somente leitura. O cliente é o da Glina, pela referência externa. O período é inclusivo e
limitado a 366 dias; início e fim podem ser o mesmo dia. Toda apólice em que o cliente já teve
movimento até o fim do período aparece em todos os dias, com zero quando não há nada.

A quantidade de cada dia vem da soma dos movimentos até o fim do dia (UTC), então já inclui as
reprecificações. O preço de cada dia vem da gestão numa chamada só por apólice
(`DailyPriceReader.get_daily_prices`), com a mesma regra da consulta de um dia; o valor é
quantidade vezes preço, exato, com todas as casas. Nunca volte a pedir um dia por vez ao leitor
real: um ano com 3 apólices viravam ~1.100 chamadas e o porteiro desistia em 5 s.

Erros: cliente desconhecido → `NotFoundError` (`customer_not_found`); período inválido →
`PositionQueryError`; gestão sem preço ou fora do ar → `PriceReadError`.
"""

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from typing import Any
from uuid import UUID

from maud.modules.customers.api import get_customer
from maud.modules.operations.domain.operation import CustomerType
from maud.modules.operations.domain.position import (
    MovementDelta,
    daily_quantities,
    end_of_day,
    market_value,
)
from maud.modules.operations.features.list_customer_positions.schemas import PositionListItem
from maud.modules.operations.models import PositionBalance, PositionMovement
from maud.modules.operations.ports import (
    DailyPriceReader,
    PriceQuote,
    PriceReader,
    get_price_reader,
)

MAX_DATE_RANGE_DAYS = 366
QUANTITY_PLACES = 8
PRICE_PLACES = 12
MARKET_VALUE_PLACES = QUANTITY_PLACES + PRICE_PLACES  # o produto exato nunca passa disso


class PositionQueryError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


@dataclass(frozen=True)
class ListCustomerPositionsQuery:
    customer_external_reference: str
    start_date: date
    end_date: date


def execute(
    query: ListCustomerPositionsQuery, price_reader: PriceReader | None = None
) -> list[PositionListItem]:
    # 1. Validar o período e achar o cliente da Glina.
    _validate_date_range(query.start_date, query.end_date)
    reference = query.customer_external_reference.strip()
    customer = get_customer(CustomerType.CLIENT.value, reference)

    # 2. Carregar os movimentos até o fim do período, agrupados por apólice.
    movements = PositionMovement.objects.select_related("policy").filter(
        customer_id=customer.id, effective_at__lt=end_of_day(query.end_date)
    )
    policies: dict[UUID, Any] = {}
    deltas: dict[UUID, list[MovementDelta]] = defaultdict(list)
    for movement in movements:
        policies[movement.policy_id] = movement.policy
        deltas[movement.policy_id].append(
            MovementDelta(movement.effective_at, movement.quantity_delta, movement.reserved_delta)
        )
    position_ids = dict(
        PositionBalance.objects.filter(customer_id=customer.id).values_list("policy_id", "id")
    )

    # 3. Montar dia a dia; os preços do período vêm numa chamada só por apólice.
    reader = price_reader or get_price_reader()
    items = []
    for policy_id, policy in sorted(policies.items(), key=lambda pair: pair[1].product_code):
        quotes = _daily_quotes(reader, policy.product_code, policy.currency, query)
        for day in daily_quantities(deltas[policy_id], query.start_date, query.end_date):
            quote = quotes[day.position_date]
            items.append(
                PositionListItem(
                    position_id=position_ids.get(policy_id),
                    position_date=day.position_date,
                    customer_external_reference=reference,
                    product_code=policy.product_code,
                    policy_name=policy.name,
                    quantity=_decimal(day.quantity, QUANTITY_PLACES),
                    reserved_quantity=_decimal(day.reserved_quantity, QUANTITY_PLACES),
                    available_quantity=_decimal(day.available_quantity, QUANTITY_PLACES),
                    unit_price=_decimal(quote.unit_price, PRICE_PLACES),
                    currency=quote.currency,
                    price_reference_date=quote.reference_date,
                    price_status=quote.status.value,
                    is_default_price=quote.is_default,
                    market_value=_decimal(
                        market_value(day.quantity, quote.unit_price), MARKET_VALUE_PLACES
                    ),
                )
            )
    items.sort(key=lambda item: (item.position_date, item.product_code))
    return items


def _daily_quotes(
    reader: PriceReader, product_code: str, currency: str, query: ListCustomerPositionsQuery
) -> dict[date, PriceQuote]:
    """Preço de cada dia do período. O leitor real da gestão faz isso numa chamada; leitores que
    só sabem um dia (fakes de teste) caem no dia a dia."""
    if isinstance(reader, DailyPriceReader):
        return reader.get_daily_prices(
            product_code=product_code,
            currency=currency,
            start_date=query.start_date,
            end_date=query.end_date,
        )
    days = (query.end_date - query.start_date).days + 1
    return {
        on: reader.get_price(product_code=product_code, currency=currency, on=on)
        for on in (query.start_date + timedelta(days=offset) for offset in range(days))
    }


def _validate_date_range(start_date: date, end_date: date) -> None:
    if start_date > end_date:
        raise PositionQueryError(
            "invalid_date_range",
            "A data inicial deve ser anterior ou igual à data final.",
        )
    if (end_date - start_date).days >= MAX_DATE_RANGE_DAYS:
        raise PositionQueryError(
            "date_range_too_large",
            "O período máximo da consulta é de 366 dias, incluindo as duas datas.",
        )


def _decimal(value: Decimal, places: int) -> str:
    return f"{value:.{places}f}"
