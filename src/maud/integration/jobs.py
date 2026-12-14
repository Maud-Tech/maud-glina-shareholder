"""Jobs do módulo integration. Quando cada um roda está em maud/jobs/schedule.py."""

import logging

from django.conf import settings

from maud.integration.adapters.management.client import ManagementCapitalMovementClient
from maud.integration.adapters.webhook.client import WebhookClient
from maud.integration.features.dispatch_management_capital_movements.handler import (
    execute as dispatch_management,
)
from maud.integration.features.dispatch_management_capital_movements.handler import (
    execute_one as dispatch_one_management,
)
from maud.integration.features.dispatch_outbox.handler import execute as dispatch

log = logging.getLogger(__name__)


def dispatch_outbox() -> None:
    """Entrega ao parceiro os avisos pendentes do outbox."""
    if not settings.WEBHOOK_URL:
        log.debug("WEBHOOK_URL não configurada: avisos ficam na fila")
        return

    webhook = WebhookClient(url=settings.WEBHOOK_URL, secret=settings.WEBHOOK_SECRET)
    result = dispatch(webhook, exclude_event_prefixes=("management.",))

    if result.sent or result.failed:
        log.info("outbox: %d enviados, %d falharam", result.sent, result.failed)


def dispatch_management_capital_movements() -> None:
    """Entrega aportes e resgates liquidados ao Management."""
    if not settings.MANAGEMENT_API_URL or not settings.MANAGEMENT_API_KEY:
        log.debug("Management não configurado: movimentos de capital ficam na fila")
        return
    client = ManagementCapitalMovementClient(
        settings.MANAGEMENT_API_URL,
        settings.MANAGEMENT_API_KEY,
        settings.MANAGEMENT_API_TIMEOUT_SECONDS,
    )
    result = dispatch_management(client)
    if result.sent or result.deferred or result.failed:
        log.info(
            "management: %d enviados, %d pendentes, %d falharam",
            result.sent,
            result.deferred,
            result.failed,
        )


def dispatch_management_capital_movement_now(event_id: str) -> None:
    """Primeira tentativa logo após o commit; o Worker continua sendo a retaguarda."""
    if not settings.MANAGEMENT_API_URL or not settings.MANAGEMENT_API_KEY:
        return
    try:
        client = ManagementCapitalMovementClient(
            settings.MANAGEMENT_API_URL,
            settings.MANAGEMENT_API_KEY,
            settings.MANAGEMENT_API_TIMEOUT_SECONDS,
        )
        result = dispatch_one_management(client, event_id)
        if result.deferred:
            log.warning("management: movimento preservado como pendente")
        elif result.failed:
            log.warning("management: entrega imediata falhou e seguirá na fila")
    except Exception:
        log.exception("management: falha inesperada na entrega imediata; evento segue na fila")
