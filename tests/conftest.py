from collections.abc import Iterator
from datetime import date
from decimal import Decimal

import pytest

from maud.modules.operations.ports import (
    PolicyPriceStatus,
    PriceQuote,
    PriceReader,
    configure_price_reader,
    get_price_reader,
)


class AcceptancePriceReader:
    def get_price(self, *, product_code: str, currency: str, on: date) -> PriceQuote:
        return PriceQuote(
            Decimal("10"), currency, on, PolicyPriceStatus.PRELIMINARY, is_default=True
        )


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
