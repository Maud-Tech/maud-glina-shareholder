"""Despachar eventos internos de capital com retentativa pelo outbox."""

from dataclasses import dataclass

from django.db import transaction

from maud.integration.adapters.management.client import (
    CapitalMovementSender,
    ManagementBusinessPendingError,
    ManagementDeliveryError,
)
from maud.shared import outbox
from maud.shared.models import OutboxEvent


@dataclass(frozen=True)
class DispatchManagementResult:
    sent: int
    deferred: int
    failed: int


def _deliver(sender: CapitalMovementSender, event: OutboxEvent) -> str:
    try:
        sender.send(event.payload, idempotency_key=event.aggregate_id)
    except ManagementBusinessPendingError as error:
        outbox.mark_deferred(event, str(error))
        return "deferred"
    except ManagementDeliveryError as error:
        outbox.mark_retryable_failure(event, str(error))
        return "failed"
    outbox.mark_sent(event)
    return "sent"


def execute(sender: CapitalMovementSender, *, batch_size: int = 50) -> DispatchManagementResult:
    sent = 0
    deferred = 0
    failed = 0
    with transaction.atomic():
        for event in outbox.claim_batch(
            limit=batch_size, event_type_prefix="management.capital_movement_"
        ):
            result = _deliver(sender, event)
            if result == "failed":
                failed += 1
            elif result == "deferred":
                deferred += 1
            else:
                sent += 1
    return DispatchManagementResult(sent=sent, deferred=deferred, failed=failed)


def execute_one(sender: CapitalMovementSender, event_id: str) -> DispatchManagementResult:
    with transaction.atomic():
        event = (
            OutboxEvent.objects.select_for_update()
            .filter(
                pk=event_id,
                status=OutboxEvent.Status.PENDING,
                event_type__startswith="management.capital_movement_",
            )
            .first()
        )
        if event is None:
            return DispatchManagementResult(sent=0, deferred=0, failed=0)
        result = _deliver(sender, event)
    return DispatchManagementResult(
        sent=int(result == "sent"),
        deferred=int(result == "deferred"),
        failed=int(result == "failed"),
    )
