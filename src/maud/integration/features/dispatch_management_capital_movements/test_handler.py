from datetime import UTC, datetime, timedelta

import pytest
from django.db import transaction

from maud.integration.adapters.management.fake import FakeCapitalMovementSender
from maud.integration.features.dispatch_management_capital_movements.handler import execute
from maud.shared import outbox
from maud.shared.clock import FixedClock, use_clock
from maud.shared.models import OutboxEvent

pytestmark = pytest.mark.django_db

START = datetime(2026, 12, 14, 12, 0, tzinfo=UTC)


def publish_movement() -> OutboxEvent:
    with transaction.atomic():
        return outbox.publish(
            "management.capital_movement_settled",
            aggregate_type="operation",
            aggregate_id="ad844ab0-524e-4536-b753-e95c7a12f16e",
            payload={"operation_id": "ad844ab0-524e-4536-b753-e95c7a12f16e"},
        )


def test_management_acceptance_marks_event_delivered() -> None:
    with use_clock(FixedClock(START)):
        event = publish_movement()
        sender = FakeCapitalMovementSender()

        result = execute(sender)

    event.refresh_from_db()
    assert result.sent == 1
    assert event.status == OutboxEvent.Status.SENT
    assert sender.sent == [(event.payload, event.aggregate_id)]


def test_management_failure_keeps_event_for_retry() -> None:
    clock = FixedClock(START)
    with use_clock(clock):
        event = publish_movement()
        sender = FakeCapitalMovementSender(failures_before_success=1)

        first = execute(sender)
        clock.advance(timedelta(seconds=30))
        second = execute(sender)

    event.refresh_from_db()
    assert (first.failed, second.sent) == (1, 1)
    assert event.status == OutboxEvent.Status.SENT
