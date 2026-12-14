"""Fachada pública do módulo policies: a ÚNICA coisa que outros módulos podem importar daqui.

Funções aqui recebem e devolvem tipos simples ou dataclasses do domain (nunca models do ORM).
Mudar uma assinatura deste arquivo é mudança de contrato entre frentes: combine antes.
"""

from dataclasses import dataclass
from uuid import UUID

from maud.modules.policies.models import Policy
from maud.modules.policies.ports import PolicyReader, configure_policy_reader
from maud.shared.errors import DomainError, NotFoundError


@dataclass(frozen=True, slots=True)
class PolicyInfo:
    id: UUID
    product_code: str
    name: str
    currency: str


def get_policy_by_product_code(product_code: str) -> PolicyInfo:
    code = _valid_product_code(product_code)
    policy = Policy.objects.filter(product_code=code).first()
    if policy is None:
        from maud.modules.policies.features.sync_policy.handler import execute as sync_policy

        try:
            policy = sync_policy(code)
        except RuntimeError as error:
            raise NotFoundError("Apólice não encontrada.", code="policy_not_found") from error
    return PolicyInfo(policy.id, policy.product_code, policy.name, policy.currency)


def find_policy_by_product_code(product_code: str) -> PolicyInfo | None:
    """Só a cópia local, sem perguntar à gestão: `None` se o passivo nunca viu o produto."""
    code = _valid_product_code(product_code)
    policy = Policy.objects.filter(product_code=code).first()
    if policy is None:
        return None
    return PolicyInfo(policy.id, policy.product_code, policy.name, policy.currency)


def get_policy_accepting_operations(
    product_code: str, reader: PolicyReader | None = None
) -> PolicyInfo:
    """Para criar operação: confirma na gestão, na hora e sem cache, que o produto aceita.

    Recusa com 422 `policy_not_accepting_operations` (com os motivos da gestão) ou
    `policy_status_unavailable` (gestão sem resposta). Nunca use em liquidar ou cancelar.
    """
    code = _valid_product_code(product_code)
    from maud.modules.policies.features.get_policy_accepting_operations.handler import (
        execute as get_accepting,
    )

    policy = get_accepting(code, reader)
    return PolicyInfo(policy.id, policy.product_code, policy.name, policy.currency)


def _valid_product_code(product_code: str) -> str:
    code = product_code.strip()
    if len(code) != 12 or not code.isascii() or not code.isdigit():
        raise DomainError("Código do produto inválido.", code="product_code_invalid")
    return code


__all__ = [
    "PolicyInfo",
    "PolicyReader",
    "configure_policy_reader",
    "find_policy_by_product_code",
    "get_policy_accepting_operations",
    "get_policy_by_product_code",
]
