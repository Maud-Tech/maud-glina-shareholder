"""Cliente HTTP da consulta síncrona de preço no Management."""

import json
import urllib.error
import urllib.parse
import urllib.request
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Any
from uuid import UUID

from maud.modules.operations.ports import PolicyPriceStatus, PriceQuote, PriceReadError
from maud.modules.policies.ports import PolicyReadError, PolicySource


class ManagementPolicyReader:
    def __init__(self, base_url: str, api_key: str, timeout_seconds: int = 5) -> None:
        self._base_url = base_url.rstrip("/")
        self._api_key = api_key
        self._timeout_seconds = timeout_seconds

    def get_by_product_code(self, product_code: str) -> PolicySource | None:
        query = urllib.parse.urlencode({"code": product_code, "limit": 2, "offset": 0})
        request = urllib.request.Request(
            f"{self._base_url}/api/v1/products?{query}",
            headers={"Accept": "application/json", "X-Api-Key": self._api_key},
            method="GET",
        )
        try:
            with urllib.request.urlopen(request, timeout=self._timeout_seconds) as response:
                body = response.read()
                status = response.status
        except urllib.error.HTTPError as error:
            raise PolicyReadError(f"Management respondeu {error.code}") from error
        except (urllib.error.URLError, TimeoutError) as error:
            raise PolicyReadError("Management indisponível") from error
        if status != 200:
            raise PolicyReadError(f"Management respondeu {status}")
        return map_policy_response(body, product_code)


def map_policy_response(body: bytes, product_code: str) -> PolicySource | None:
    try:
        payload: Any = json.loads(body)
        items = payload["items"]
        count = payload["count"]
        if not isinstance(items, list) or not isinstance(count, int):
            raise ValueError
        if count == 0 and not items:
            return None
        if count != 1 or len(items) != 1 or not isinstance(items[0], dict):
            raise ValueError
        item = items[0]
        response_code = item["code"]
        policy_id = UUID(item["policy_id"])
        name = item["name"]
        currency = item["base_currency"]
    except (KeyError, TypeError, ValueError, json.JSONDecodeError) as error:
        raise PolicyReadError("Resposta de produto inválida") from error
    if (
        response_code != product_code
        or not isinstance(name, str)
        or not name
        or not isinstance(currency, str)
        or len(currency) != 3
        or not currency.isupper()
    ):
        raise PolicyReadError("Resposta de produto divergente")
    return PolicySource(policy_id, response_code, name, currency)


class ManagementPriceReader:
    def __init__(self, base_url: str, api_key: str, timeout_seconds: int = 5) -> None:
        self._base_url = base_url.rstrip("/")
        self._api_key = api_key
        self._timeout_seconds = timeout_seconds

    def get_price(self, *, product_code: str, currency: str, on: date) -> PriceQuote:
        query = urllib.parse.urlencode({"on": on.isoformat(), "currency": currency})
        code = urllib.parse.quote(product_code, safe="")
        request = urllib.request.Request(
            f"{self._base_url}/api/v1/policies/{code}/price?{query}",
            headers={"Accept": "application/json", "X-Api-Key": self._api_key},
            method="GET",
        )
        try:
            with urllib.request.urlopen(request, timeout=self._timeout_seconds) as response:
                body = response.read()
                status = response.status
        except urllib.error.HTTPError as error:
            raise PriceReadError(f"Management respondeu {error.code}") from error
        except (urllib.error.URLError, TimeoutError) as error:
            raise PriceReadError("Management indisponível") from error
        if status != 200:
            raise PriceReadError(f"Management respondeu {status}")
        return map_price_response(body, product_code=product_code, currency=currency, on=on)


def map_price_response(body: bytes, *, product_code: str, currency: str, on: date) -> PriceQuote:
    try:
        payload: Any = json.loads(body)
        if not isinstance(payload, dict):
            raise ValueError
        response_code = payload["product_code"]
        response_currency = payload["currency"]
        reference_date = date.fromisoformat(payload["reference_date"])
        unit_price = Decimal(payload["unit_price"])
        status = PolicyPriceStatus(payload["status"])
        is_default = payload["is_default"]
    except (KeyError, TypeError, ValueError, InvalidOperation, json.JSONDecodeError) as error:
        raise PriceReadError("Resposta de preço inválida") from error
    if (
        response_code != product_code
        or response_currency != currency
        or reference_date > on
        or not unit_price.is_finite()
        or unit_price <= 0
        or not isinstance(is_default, bool)
    ):
        raise PriceReadError("Resposta de preço divergente")
    return PriceQuote(unit_price, response_currency, reference_date, status, is_default)
