"""Superfície pública dos adaptadores de integração."""

from maud.integration.adapters.management.client import (
    ManagementPolicyReader,
    ManagementPriceReader,
)
from maud.modules.operations.ports import PriceReader
from maud.modules.policies.ports import PolicyReader


def build_policy_reader(base_url: str, api_key: str, timeout_seconds: int) -> PolicyReader:
    """Monta o leitor da identidade da apólice configurado para o ambiente atual."""
    return ManagementPolicyReader(base_url, api_key, timeout_seconds)


def build_price_reader(base_url: str, api_key: str, timeout_seconds: int) -> PriceReader:
    """Monta o leitor de preço configurado para o ambiente atual."""
    return ManagementPriceReader(base_url, api_key, timeout_seconds)
