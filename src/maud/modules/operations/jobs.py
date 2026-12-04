"""Jobs do módulo operations."""

from maud.modules.operations.features.expire_buy_reservations.handler import execute


def expire_buy_reservations() -> None:
    execute()
