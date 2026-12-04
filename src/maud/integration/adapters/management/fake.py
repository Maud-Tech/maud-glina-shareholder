"""Leitor temporário de preço até a gestão expor sua API de leitura."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from maud.modules.operations.ports import PriceQuote


@dataclass(frozen=True, slots=True)
class FixedPriceReader:
    unit_price: Decimal = Decimal("10")

    def get_price(self, *, product_code: str, currency: str, on: date) -> PriceQuote:
        return PriceQuote(self.unit_price, currency, on)
