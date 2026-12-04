"""Superfície pública dos adaptadores de integração."""

from decimal import Decimal

from maud.integration.adapters.management.fake import FixedPriceReader
from maud.modules.operations.ports import PriceReader


def build_price_reader(price: Decimal) -> PriceReader:
    """Monta o leitor de preço configurado para o ambiente atual."""
    return FixedPriceReader(price)
