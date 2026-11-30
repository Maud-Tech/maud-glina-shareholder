"""Regras puras da relação do titular com as apólices. Sem Django, sem banco.

O titular aponta para o cliente (módulo `customers`), que guarda a referência da Glina.
A relação titular × apólice tem início, término e status; o banco repete as mesmas regras em
constraints (models.py).
"""

from dataclasses import dataclass
from datetime import date
from enum import StrEnum

from maud.shared.errors import DomainError


class HolderPolicyStatus(StrEnum):
    ACTIVE = "ACTIVE"
    SUSPENDED = "SUSPENDED"
    ENDED = "ENDED"


@dataclass(frozen=True)
class HolderPolicyPeriod:
    """Início, término e status de uma relação, já conferidos."""

    start_date: date
    end_date: date | None
    status: HolderPolicyStatus


def validate_holder_policy_period(
    *, start_date: date, end_date: date | None, status: HolderPolicyStatus
) -> HolderPolicyPeriod:
    """Término não vem antes do início; encerrada sempre tem término, ativa e suspensa nunca têm."""
    if end_date is not None and end_date < start_date:
        raise DomainError(
            "A data de término não pode ser antes da data de início.",
            code="holder_policy_end_before_start",
        )
    if status is HolderPolicyStatus.ENDED and end_date is None:
        raise DomainError(
            "Relação encerrada precisa da data de término.", code="holder_policy_end_date_required"
        )
    if status is not HolderPolicyStatus.ENDED and end_date is not None:
        raise DomainError(
            "Só relação encerrada tem data de término.", code="holder_policy_end_date_not_allowed"
        )
    return HolderPolicyPeriod(start_date=start_date, end_date=end_date, status=status)
