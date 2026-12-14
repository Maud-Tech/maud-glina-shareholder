"""Fakes do adapter da gestão, para testes sem rede."""

from typing import Any

from maud.integration.adapters.management.client import (
    ManagementBusinessPendingError,
    ManagementDeliveryError,
)
from maud.modules.policies.ports import PolicyReadError, PolicySource


class FakeCapitalMovementSender:
    def __init__(self, failures_before_success: int = 0, pending_reason: str = "") -> None:
        self.failures_before_success = failures_before_success
        self.pending_reason = pending_reason
        self.sent: list[tuple[dict[str, Any], str]] = []

    def send(self, payload: dict[str, Any], *, idempotency_key: str) -> None:
        if self.failures_before_success > 0:
            self.failures_before_success -= 1
            raise ManagementDeliveryError("Management indisponível")
        if self.pending_reason:
            raise ManagementBusinessPendingError(self.pending_reason)
        self.sent.append((payload, idempotency_key))


class FakePolicyReader:
    """Devolve a apólice cadastrada por código; `unavailable` simula a gestão fora do ar."""

    def __init__(self, *sources: PolicySource, unavailable: bool = False) -> None:
        self.sources = {source.product_code: source for source in sources}
        self.unavailable = unavailable
        self.calls: list[str] = []

    def get_by_product_code(self, product_code: str) -> PolicySource | None:
        self.calls.append(product_code)
        if self.unavailable:
            raise PolicyReadError("Management indisponível")
        return self.sources.get(product_code)
