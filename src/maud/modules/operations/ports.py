"""Porta da leitura síncrona de preço no app de gestão."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from enum import StrEnum
from typing import Protocol


class PolicyPriceStatus(StrEnum):
    PRELIMINARY = "PRELIMINARY"
    FINAL = "FINAL"


class PriceReadError(Exception):
    """A gestão não entregou uma cotação válida para a operação."""


@dataclass(frozen=True, slots=True)
class PriceQuote:
    unit_price: Decimal
    currency: str
    reference_date: date
    status: PolicyPriceStatus = PolicyPriceStatus.FINAL
    is_default: bool = False


class PriceReader(Protocol):
    def get_price(self, *, product_code: str, currency: str, on: date) -> PriceQuote: ...


_reader: PriceReader | None = None


def configure_price_reader(reader: PriceReader) -> None:
    global _reader
    _reader = reader


def get_price_reader() -> PriceReader:
    if _reader is None:
        raise RuntimeError("PriceReader não configurado")
    return _reader
