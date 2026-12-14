"""Despachar eventos internos de capital com retentativa pelo outbox."""

from dataclasses import dataclass

from django.db import transaction

from maud.integration.adapters.management.client import (
    CapitalMovementSender,
    ManagementDeliveryError,
)
from maud.shared import outbox


@dataclass(frozen=True)
class DispatchManagementResult:
    sent: int
    failed: int


def execute(sender: CapitalMovementSender, *, batch_size: int = 50) -> DispatchManagementResult:
    sent = 0
    failed = 0
    with transaction.atomic():
        for event in outbox.claim_batch(
            limit=batch_size, event_type_prefix="management.capital_movement_"
        ):
            try:
                sender.send(event.payload, idempotency_key=event.aggregate_id)
            except ManagementDeliveryError as error:
                outbox.mark_failed(event, str(error))
                failed += 1
            else:
                outbox.mark_sent(event)
                sent += 1
    return DispatchManagementResult(sent=sent, failed=failed)
