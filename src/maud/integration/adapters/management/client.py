"""Clientes HTTP de leitura e entrega no Management."""

import json
import urllib.error
import urllib.parse
import urllib.request
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Any, Protocol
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
        # Opcionais para quem só sincroniza a identidade; quem decide operar exige os dois.
        accepts_operations = item.get("accepts_operations")
        blockers = item.get("operation_blockers", [])
        if accepts_operations is not None and not isinstance(accepts_operations, bool):
            raise ValueError
        if not isinstance(blockers, list) or not all(isinstance(b, str) for b in blockers):
            raise ValueError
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
    return PolicySource(
        policy_id,
        response_code,
        name,
        currency,
        accepts_operations=accepts_operations,
        operation_blockers=tuple(blockers),
    )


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

    def get_daily_prices(
        self, *, product_code: str, currency: str, start_date: date, end_date: date
    ) -> dict[date, PriceQuote]:
        query = urllib.parse.urlencode(
            {
                "start_date": start_date.isoformat(),
                "end_date": end_date.isoformat(),
                "currency": currency,
            }
        )
        code = urllib.parse.quote(product_code, safe="")
        request = urllib.request.Request(
            f"{self._base_url}/api/v1/policies/{code}/daily-prices?{query}",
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
        return map_daily_prices_response(
            body,
            product_code=product_code,
            currency=currency,
            start_date=start_date,
            end_date=end_date,
        )


def map_daily_prices_response(
    body: bytes, *, product_code: str, currency: str, start_date: date, end_date: date
) -> dict[date, PriceQuote]:
    """Um preço por dia, sem faltar nem sobrar dia; qualquer divergência recusa tudo."""
    try:
        payload: Any = json.loads(body)
        if not isinstance(payload, dict):
            raise ValueError
        if payload["product_code"] != product_code or payload["currency"] != currency:
            raise PriceReadError("Resposta de preço divergente")
        quotes: dict[date, PriceQuote] = {}
        for item in payload["prices"]:
            on = date.fromisoformat(item["on"])
            reference_date = date.fromisoformat(item["reference_date"])
            unit_price = Decimal(item["unit_price"])
            status = PolicyPriceStatus(item["status"])
            is_default = item["is_default"]
            if (
                on in quotes
                or reference_date > on
                or not unit_price.is_finite()
                or unit_price <= 0
                or not isinstance(is_default, bool)
            ):
                raise PriceReadError("Resposta de preço divergente")
            quotes[on] = PriceQuote(unit_price, currency, reference_date, status, is_default)
    except PriceReadError:
        raise
    except (KeyError, TypeError, ValueError, InvalidOperation, json.JSONDecodeError) as error:
        raise PriceReadError("Resposta de preço inválida") from error
    expected = (end_date - start_date).days + 1
    if len(quotes) != expected or min(quotes) != start_date or max(quotes) != end_date:
        raise PriceReadError("Resposta de preço sem todos os dias do período")
    return quotes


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


class ManagementDeliveryError(Exception):
    """O Management não confirmou o recebimento."""


class ManagementBusinessPendingError(Exception):
    """O Management preservou o movimento, mas ainda não conseguiu boletá-lo."""


class CapitalMovementSender(Protocol):
    def send(self, payload: dict[str, Any], *, idempotency_key: str) -> None: ...


class ManagementCapitalMovementClient:
    def __init__(self, base_url: str, api_key: str, timeout_seconds: int = 5) -> None:
        self._url = f"{base_url.rstrip('/')}/api/v1/capital-movements/settled"
        self._api_key = api_key
        self._timeout = timeout_seconds

    def send(self, payload: dict[str, Any], *, idempotency_key: str) -> None:
        request = urllib.request.Request(
            self._url,
            data=json.dumps(payload).encode(),
            headers={
                "Content-Type": "application/json",
                "X-Api-Key": self._api_key,
                "Idempotency-Key": idempotency_key,
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=self._timeout) as response:
                status = response.status
                body = response.read()
        except urllib.error.HTTPError as error:
            raise ManagementDeliveryError(f"Management respondeu {error.code}") from error
        except (urllib.error.URLError, TimeoutError) as error:
            raise ManagementDeliveryError(f"Management indisponível: {error}") from error
        if not 200 <= status < 300:
            raise ManagementDeliveryError(f"Management respondeu {status}")
        try:
            result: Any = json.loads(body)
            movement_status = result["status"]
            pending_reason = result.get("pending_reason", "")
            response_operation_id = result["operation_id"]
            ticket_id = result.get("ticket_id")
        except (KeyError, TypeError, json.JSONDecodeError) as error:
            raise ManagementDeliveryError("Management respondeu fora do contrato") from error
        if response_operation_id != payload.get("operation_id"):
            raise ManagementDeliveryError("Management respondeu para outra operação")
        if movement_status == "BOOKED" and isinstance(ticket_id, str) and ticket_id:
            return
        if movement_status == "PENDING" and isinstance(pending_reason, str) and pending_reason:
            raise ManagementBusinessPendingError(pending_reason)
        raise ManagementDeliveryError("Management respondeu fora do contrato")
