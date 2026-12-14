"""Confirmar na gestão, na hora, que o produto aceita operação nova.

Chamado por quem vai criar operação. Pergunta à gestão a cada vez, sem cópia local nem cache:
o status do produto (ativo, inativo, encerrado, apólice vencida, sem regulamento...) é decidido
lá e pode mudar a qualquer momento. Quem já existe (liquidar, cancelar) não passa por aqui.

Invariantes:
- Sem resposta clara da gestão, não opera: `accepts_operations` ausente conta como "não aceita".
- A identidade local (id da gestão e moeda) não muda; se a gestão devolver outra, recusa.
- O nome da cópia local é atualizado com o da gestão (é só exibição).

Erros: 404 policy_not_found · 422 product_code_invalid, policy_not_accepting_operations,
policy_status_unavailable, policy_out_of_sync
"""

from django.db import transaction

from maud.modules.policies.models import Policy
from maud.modules.policies.ports import PolicyReader, PolicyReadError, get_policy_reader
from maud.shared.clock import get_clock
from maud.shared.errors import DomainError, NotFoundError


@transaction.atomic
def execute(product_code: str, reader: PolicyReader | None = None) -> Policy:
    # 1. Pergunta à gestão agora: identidade e se aceita operações.
    try:
        source = (reader or get_policy_reader()).get_by_product_code(product_code)
    except PolicyReadError as error:
        raise DomainError(
            "Não foi possível confirmar com a gestão se o produto aceita operações.",
            code="policy_status_unavailable",
        ) from error
    if source is None:
        raise NotFoundError("Apólice não encontrada.", code="policy_not_found")

    # 2. Só segue com "sim" explícito da gestão.
    if source.accepts_operations is not True:
        reasons = ", ".join(source.operation_blockers) or "motivo não informado pela gestão"
        raise DomainError(
            f"O produto {product_code} não aceita operações agora ({reasons}).",
            code="policy_not_accepting_operations",
        )

    # 3. Confere a identidade local e atualiza o nome; primeira vez, grava a apólice.
    now = get_clock().now()
    policy = Policy.objects.select_for_update().filter(product_code=source.product_code).first()
    if policy is None:
        return Policy.objects.create(
            management_policy_id=source.management_policy_id,
            product_code=source.product_code,
            name=source.name,
            currency=source.currency,
            synced_at=now,
        )
    if (policy.management_policy_id, policy.currency) != (
        source.management_policy_id,
        source.currency,
    ):
        raise DomainError(
            "A apólice na gestão não confere com a cópia do passivo. Avise a Maud.",
            code="policy_out_of_sync",
        )
    policy.name = source.name
    policy.synced_at = now
    policy.save(update_fields=["name", "synced_at", "updated_at"])
    return policy
