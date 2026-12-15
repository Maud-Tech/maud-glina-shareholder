import json
from datetime import date
from decimal import Decimal
from typing import Any

import pytest

from maud.integration.adapters.management.client import (
    ManagementPriceReader,
    map_daily_prices_response,
)
from maud.integration.adapters.management.tests.test_client import Response
from maud.modules.operations.ports import DailyPriceReader, PriceReadError

START, END = date(2026, 12, 1), date(2026, 12, 2)


def item(on: str, **changes: Any) -> dict[str, Any]:
    data = {
        "on": on,
        "unit_price": "10.250000000000",
        "reference_date": on,
        "version": 1,
        "status": "FINAL",
        "is_default": False,
    }
    data.update(changes)
    return data


def payload(*items: dict[str, Any], currency: str = "USD") -> bytes:
    return json.dumps(
        {
            "product_code": "202612000001",
            "currency": currency,
            "start_date": "2026-12-01",
            "end_date": "2026-12-02",
            "prices": list(items),
        }
    ).encode()


def mapped(body: bytes) -> dict[date, Any]:
    return map_daily_prices_response(
        body, product_code="202612000001", currency="USD", start_date=START, end_date=END
    )


def test_every_day_of_the_period_is_mapped() -> None:
    quotes = mapped(
        payload(
            item(
                "2026-12-01",
                unit_price="10",
                is_default=True,
                version=None,
                reference_date="2026-12-01",
            ),
            item("2026-12-02"),
        )
    )

    assert quotes[START].is_default is True
    assert quotes[END].unit_price == Decimal("10.250000000000")


@pytest.mark.parametrize(
    "body",
    [
        payload(item("2026-12-01")),  # faltou um dia
        payload(item("2026-12-01"), item("2026-12-01")),  # dia repetido
        payload(item("2026-12-01"), item("2026-12-03")),  # dia fora do período
        payload(item("2026-12-01"), item("2026-12-02", reference_date="2026-12-03")),
        payload(item("2026-12-01"), item("2026-12-02", unit_price="0")),
        payload(item("2026-12-01"), item("2026-12-02"), currency="EUR"),
        b"not-json",
    ],
)
def test_incomplete_or_divergent_response_is_rejected(body: bytes) -> None:
    with pytest.raises(PriceReadError):
        mapped(body)


def test_one_request_for_the_whole_period(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[str] = []

    def open_request(request: Any, timeout: int) -> Response:
        calls.append(request.full_url)
        return Response(payload(item("2026-12-01"), item("2026-12-02")))

    monkeypatch.setattr("urllib.request.urlopen", open_request)
    reader = ManagementPriceReader("http://management:8000/", "secret")

    reader.get_daily_prices(
        product_code="202612000001", currency="USD", start_date=START, end_date=END
    )

    assert isinstance(reader, DailyPriceReader)
    assert calls == [
        "http://management:8000/api/v1/policies/202612000001/daily-prices"
        "?start_date=2026-12-01&end_date=2026-12-02&currency=USD"
    ]
