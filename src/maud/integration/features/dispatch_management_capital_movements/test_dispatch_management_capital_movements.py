from collections.abc import Iterator
from datetime import UTC, datetime, timedelta

import pytest
from django.db import transaction

from maud.integration.adapters.management.fake import FakeCapitalMovementSender
from maud.integration.features.dispatch_management_capital_movements.handler import execute
from maud.shared import outbox
from maud.shared.clock import FixedClock, use_clock
from maud.shared.models import OutboxEvent

pytestmark = pytest.mark.django_db
START = datetime(2026, 12, 5, 12, tzinfo=UTC)


@pytest.fixture
def clock() -> Iterator[FixedClock]:
    with use_clock(FixedClock(START)) as fixed:
        yield fixed  # type: ignore[misc]


def publish() -> OutboxEvent:
    with transaction.atomic():
        return outbox.publish(
            "management.capital_movement_settled",
            aggregate_type="operation",
            aggregate_id="operation-1",
            payload={"operation_id": "operation-1"},
        )


@pytest.mark.usefixtures("clock")
def test_management_acceptance_marks_event_as_delivered() -> None:
    event = publish()
    sender = FakeCapitalMovementSender()

    result = execute(sender)

    event.refresh_from_db()
    assert (result.sent, event.status) == (1, OutboxEvent.Status.SENT)
    assert sender.sent == [({"operation_id": "operation-1"}, "operation-1")]


def test_management_delivery_failure_keeps_event_for_retry(clock: FixedClock) -> None:
    event = publish()
    sender = FakeCapitalMovementSender(failures_before_success=1)

    result = execute(sender)

    event.refresh_from_db()
    assert result.failed == 1
    assert event.status == OutboxEvent.Status.PENDING
    assert event.next_attempt_at == START + timedelta(seconds=30)
