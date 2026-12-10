import json
import urllib.error
from datetime import date
from decimal import Decimal
from email.message import Message
from typing import Any

import pytest

from maud.integration.adapters.management.client import (
    ManagementPolicyReader,
    ManagementPriceReader,
    map_policy_response,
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


def test_management_product_request_uses_exact_code_and_key(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: dict[str, Any] = {}
    payload = json.dumps(
        {
            "items": [
                {
                    "code": "202612000001",
                    "name": "Glina USD Global",
                    "base_currency": "USD",
                    "policy_id": "79e5c94e-4cf9-416e-9604-e656bf6f5c03",
                }
            ],
            "count": 1,
        }
    ).encode()

    def open_request(request: Any, timeout: int) -> Response:
        captured.update(url=request.full_url, key=request.headers["X-api-key"], timeout=timeout)
        return Response(payload)

    monkeypatch.setattr("urllib.request.urlopen", open_request)
    source = ManagementPolicyReader("http://management:8000/", "secret", 7).get_by_product_code(
        "202612000001"
    )

    assert captured == {
        "url": "http://management:8000/api/v1/products?code=202612000001&limit=2&offset=0",
        "key": "secret",
        "timeout": 7,
    }
    assert source is not None and source.name == "Glina USD Global"


def test_empty_product_response_is_not_found() -> None:
    assert map_policy_response(b'{"items":[],"count":0}', "202612999999") is None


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
