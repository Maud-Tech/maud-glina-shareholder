"""O que ainda está em aberto num produto: o que impede suspender, encerrar ou vencer a apólice.

Consulta somente leitura, usada pela gestão antes de inativar ou encerrar o produto (ou expirar a
apólice) e pela Glina, pelo porteiro, para saber se pode pedir isso. Três coisas contam, e a
resposta traz as três sempre, para a recusa citar tudo de uma vez:
- operações aguardando liquidação (`RESERVED`), de qualquer tipo e de qualquer participante;
- posições de clientes com quantidade ou reserva maior que zero;
- estoque da própria Glina (`glina_quantity`) maior que zero.

Usa só a cópia local da apólice, sem chamar a gestão (a gestão é quem chama aqui). Produto que o
passivo nunca viu não tem nada em aberto: tudo zerado.

Erros: 422 product_code_invalid.
"""

from dataclasses import dataclass
from decimal import Decimal
from uuid import UUID

from django.db.models import Count, Q, Sum

from maud.modules.operations.features.get_product_open_items.schemas import (
    CustomerPositions,
    GlinaInventory,
    PendingOperations,
    ProductOpenItemsResponse,
)
from maud.modules.operations.models import Operation, PolicyBalance, PositionBalance
from maud.modules.policies.api import find_policy_by_product_code

QUANTITY_PLACES = 8
ZERO = Decimal(0)


@dataclass(frozen=True)
class GetProductOpenItemsQuery:
    product_code: str


def execute(query: GetProductOpenItemsQuery) -> ProductOpenItemsResponse:
    # 1. Só a cópia local: produto que o passivo nunca viu não tem nada em aberto.
    policy = find_policy_by_product_code(query.product_code)
    if policy is None:
        return _response(query.product_code.strip(), [], 0, ZERO, ZERO, ZERO)

    # 2. Operações aguardando liquidação.
    operation_ids = list(
        Operation.objects.filter(policy_id=policy.id, status=Operation.Status.RESERVED)
        .order_by("created_at", "id")
        .values_list("id", flat=True)
    )

    # 3. Posições de clientes ainda com quantidade ou reserva.
    positions = PositionBalance.objects.filter(
        Q(quantity__gt=0) | Q(reserved_quantity__gt=0),
        policy_id=policy.id,
        customer__customer_type="CLIENT",
    ).aggregate(
        customers=Count("customer_id", distinct=True),
        quantity=Sum("quantity"),
        reserved=Sum("reserved_quantity"),
    )

    # 4. Estoque da própria Glina.
    balance = PolicyBalance.objects.filter(policy_id=policy.id).first()
    glina_quantity = balance.glina_quantity if balance is not None else ZERO

    return _response(
        policy.product_code,
        operation_ids,
        positions["customers"],
        positions["quantity"] or ZERO,
        positions["reserved"] or ZERO,
        glina_quantity,
    )


def _response(
    product_code: str,
    operation_ids: list[UUID],
    customers: int,
    quantity: Decimal,
    reserved: Decimal,
    glina_quantity: Decimal,
) -> ProductOpenItemsResponse:
    return ProductOpenItemsResponse(
        product_code=product_code,
        has_open_items=bool(operation_ids) or customers > 0 or glina_quantity > 0,
        pending_operations=PendingOperations(count=len(operation_ids), operation_ids=operation_ids),
        customer_positions=CustomerPositions(
            customers=customers, quantity=_decimal(quantity), reserved_quantity=_decimal(reserved)
        ),
        glina_inventory=GlinaInventory(quantity=_decimal(glina_quantity)),
    )


def _decimal(value: Decimal) -> str:
    return f"{value:.{QUANTITY_PLACES}f}"
