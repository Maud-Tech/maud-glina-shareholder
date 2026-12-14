from typing import Any

from maud.integration.adapters.management.client import ManagementDeliveryError


class FakeCapitalMovementSender:
    def __init__(self, failures_before_success: int = 0) -> None:
        self.failures_before_success = failures_before_success
        self.sent: list[tuple[dict[str, Any], str]] = []

    def send(self, payload: dict[str, Any], *, idempotency_key: str) -> None:
        if self.failures_before_success > 0:
            self.failures_before_success -= 1
            raise ManagementDeliveryError("Management indisponível")
        self.sent.append((payload, idempotency_key))
