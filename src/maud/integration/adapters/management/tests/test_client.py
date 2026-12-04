import urllib.error
from datetime import date
from decimal import Decimal
from email.message import Message
from typing import Any

import pytest

from maud.integration.adapters.management.client import (
    ManagementPriceReader,
    map_price_response,
)
from maud.modules.operations.ports import PriceReadError

ON = date(2026, 12, 4)


class Response:
    status = 200

    def __init__(self, body: bytes) -> None:
        self.body = body

    def __enter__(self) -> "Response":
        return self

    def __exit__(self, *args: object) -> None:
        return None

    def read(self) -> bytes:
        return self.body


def body(
    *,
    status: str = "FINAL",
    is_default: str = "false",
    currency: str = "USD",
) -> bytes:
    return (
        "{"
        '"product_code":"202612000001",'
        '"unit_price":"10.250000000000",'
        f'"currency":"{currency}",'
        '"reference_date":"2026-12-04",'
        '"version":1,'
        f'"status":"{status}",'
        f'"is_default":{is_default}'
        "}"
    ).encode()


def test_management_response_is_mapped_to_price_quote() -> None:
    quote = map_price_response(body(), product_code="202612000001", currency="USD", on=ON)

    assert quote.unit_price == Decimal("10.250000000000")
    assert (quote.status, quote.is_default) == ("FINAL", False)


def test_management_request_uses_product_code_currency_date_and_key(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: dict[str, Any] = {}

    def open_request(request: Any, timeout: int) -> Response:
        captured.update(url=request.full_url, key=request.headers["X-api-key"], timeout=timeout)
        return Response(body(status="PRELIMINARY", is_default="true"))

    monkeypatch.setattr("urllib.request.urlopen", open_request)
    quote = ManagementPriceReader("http://management:8000/", "secret", 7).get_price(
        product_code="202612000001", currency="USD", on=ON
    )

    assert captured == {
        "url": (
            "http://management:8000/api/v1/policies/202612000001/price?on=2026-12-04&currency=USD"
        ),
        "key": "secret",
        "timeout": 7,
    }
    assert (quote.status, quote.is_default) == ("PRELIMINARY", True)


@pytest.mark.parametrize(
    "payload",
    [body(status="UNKNOWN"), body(currency="BRL"), b"not-json"],
)
def test_invalid_management_response_is_rejected(payload: bytes) -> None:
    with pytest.raises(PriceReadError):
        map_price_response(payload, product_code="202612000001", currency="USD", on=ON)


def test_management_http_error_is_rejected_as_unavailable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fail(*args: object, **kwargs: object) -> None:
        raise urllib.error.HTTPError("url", 404, "missing", Message(), None)

    monkeypatch.setattr("urllib.request.urlopen", fail)
    with pytest.raises(PriceReadError):
        ManagementPriceReader("http://management", "secret").get_price(
            product_code="202612000001", currency="USD", on=ON
        )
