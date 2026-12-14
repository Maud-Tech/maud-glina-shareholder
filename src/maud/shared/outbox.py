"""Transactional outbox: eventos para fora gravados junto com o fato, entregues pelo Worker.

- `publish` só funciona dentro de `transaction.atomic`: se o fato não comitar, o evento não existe.
- O despachante (módulo integration) usa `claim_batch` + `mark_sent`/`mark_failed`.
- Nome de evento: "<modulo>.<fato_no_passado>", ex.: "orders.reservation_held".
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from datetime import datetime, timedelta
from typing import Any

from django.db import transaction

from maud.shared.clock import get_clock
from maud.shared.models import OutboxEvent

MAX_ATTEMPTS = 12
_BASE_BACKOFF = timedelta(seconds=30)
_MAX_BACKOFF = timedelta(hours=1)
_BUSINESS_RETRY = timedelta(minutes=5)
_immediate_dispatcher: Callable[[str], None] | None = None


def configure_immediate_dispatcher(dispatcher: Callable[[str], None]) -> None:
    global _immediate_dispatcher
    _immediate_dispatcher = dispatcher


def publish(
    event_type: str,
    *,
    aggregate_type: str,
    aggregate_id: str,
    payload: dict[str, Any],
    deliver_immediately: bool = False,
) -> OutboxEvent:
    if not transaction.get_connection().in_atomic_block:
        raise RuntimeError("outbox.publish() precisa rodar dentro de transaction.atomic()")
    now = get_clock().now()
    event = OutboxEvent.objects.create(
        event_type=event_type,
        aggregate_type=aggregate_type,
        aggregate_id=aggregate_id,
        payload=payload,
        occurred_at=now,
        next_attempt_at=now,
    )
    if deliver_immediately and _immediate_dispatcher is not None:
        transaction.on_commit(lambda: _immediate_dispatcher(str(event.id)))
    return event


def claim_batch(
    limit: int = 50,
    *,
    event_type_prefix: str | None = None,
    exclude_event_prefixes: Sequence[str] = (),
) -> list[OutboxEvent]:
    """Trava eventos vencidos (SKIP LOCKED). Chame dentro de transaction.atomic()."""
    now = get_clock().now()
    events = OutboxEvent.objects.select_for_update(skip_locked=True).filter(
        status=OutboxEvent.Status.PENDING, next_attempt_at__lte=now
    )
    if event_type_prefix is not None:
        events = events.filter(event_type__startswith=event_type_prefix)
    for prefix in exclude_event_prefixes:
        events = events.exclude(event_type__startswith=prefix)
    return list(events.order_by("occurred_at")[:limit])


def backoff_for(attempts: int) -> timedelta:
    delay: timedelta = _BASE_BACKOFF * (2 ** max(attempts - 1, 0))
    return min(delay, _MAX_BACKOFF)


def mark_sent(event: OutboxEvent) -> None:
    event.status = OutboxEvent.Status.SENT
    event.sent_at = get_clock().now()
    event.save(update_fields=["status", "sent_at", "updated_at"])


def mark_failed(event: OutboxEvent, error: str) -> None:
    event.attempts += 1
    event.last_error = error[:2000]
    now: datetime = get_clock().now()
    if event.attempts >= MAX_ATTEMPTS:
        event.status = OutboxEvent.Status.DEAD
    else:
        event.next_attempt_at = now + backoff_for(event.attempts)
    event.save(update_fields=["attempts", "last_error", "status", "next_attempt_at", "updated_at"])


def mark_retryable_failure(event: OutboxEvent, error: str) -> None:
    """Reagenda uma integração essencial sem mandar o evento para a fila morta."""
    event.attempts += 1
    event.last_error = error[:2000]
    event.status = OutboxEvent.Status.PENDING
    event.next_attempt_at = get_clock().now() + backoff_for(event.attempts)
    event.save(update_fields=["attempts", "last_error", "status", "next_attempt_at", "updated_at"])


def mark_deferred(event: OutboxEvent, reason: str) -> None:
    """Mantém uma pendência de negócio na fila sem consumir tentativas de transporte."""
    event.last_error = reason[:2000]
    event.next_attempt_at = get_clock().now() + _BUSINESS_RETRY
    event.save(update_fields=["last_error", "next_attempt_at", "updated_at"])
