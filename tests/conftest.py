from collections.abc import Iterator
from datetime import date, timedelta
from decimal import Decimal

import pytest
from django.apps import apps

from maud.modules.operations.ports import (
    PolicyPriceStatus,
    PriceQuote,
    PriceReader,
    configure_price_reader,
    get_price_reader,
)
from maud.modules.policies.api import PolicyReader, configure_policy_reader
from maud.modules.policies.ports import PolicySource, get_policy_reader


class AcceptancePriceReader:
    def get_price(self, *, product_code: str, currency: str, on: date) -> PriceQuote:
        return PriceQuote(
            Decimal("10"), currency, on, PolicyPriceStatus.PRELIMINARY, is_default=True
        )

    def get_daily_prices(
        self, *, product_code: str, currency: str, start_date: date, end_date: date
    ) -> dict[date, PriceQuote]:
        days = (end_date - start_date).days + 1
        return {
            on: self.get_price(product_code=product_code, currency=currency, on=on)
            for on in (start_date + timedelta(days=offset) for offset in range(days))
        }


@pytest.fixture(autouse=True)
def management_price() -> Iterator[None]:
    """Aceitação do Shareholder isola o contrato; o cliente HTTP tem testes próprios."""
    __import__("maud.config.api")
    previous: PriceReader | None
    try:
        previous = get_price_reader()
    except RuntimeError:
        previous = None
    configure_price_reader(AcceptancePriceReader())
    yield
    if previous is not None:
        configure_price_reader(previous)


class AcceptancePolicyReader:
    """A gestão aceita operações nas apólices gravadas pelo cenário, salvo as de `blocked`."""

    def __init__(self) -> None:
        self.blocked: dict[str, tuple[str, ...]] = {}

    def get_by_product_code(self, product_code: str) -> PolicySource | None:
        policy = apps.get_model("policies", "Policy").objects.filter(product_code=product_code)
        found = policy.first()
        if found is None:
            return None
        blockers = self.blocked.get(product_code, ())
        return PolicySource(
            found.management_policy_id,
            found.product_code,
            found.name,
            found.currency,
            accepts_operations=not blockers,
            operation_blockers=blockers,
        )


@pytest.fixture(autouse=True)
def management_policy() -> Iterator[AcceptancePolicyReader]:
    """Criar operação confere na gestão se o produto aceita; aqui, sem rede."""
    __import__("maud.config.api")
    previous: PolicyReader | None
    try:
        previous = get_policy_reader()
    except RuntimeError:
        previous = None
    reader = AcceptancePolicyReader()
    configure_policy_reader(reader)
    yield reader
    if previous is not None:
        configure_policy_reader(previous)
