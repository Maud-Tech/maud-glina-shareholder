"""Superfície pública dos adaptadores de integração."""

from maud.integration.adapters.management.client import ManagementPriceReader
from maud.modules.operations.ports import PriceReader


def build_price_reader(base_url: str, api_key: str, timeout_seconds: int) -> PriceReader:
    """Monta o leitor de preço configurado para o ambiente atual."""
    return ManagementPriceReader(base_url, api_key, timeout_seconds)
