"""Consultar o saldo corrente da apólice pelo código compartilhado do produto.

Consulta somente leitura. Uma apólice que ainda não recebeu movimentação não possui
`PolicyBalance` e, nesse caso, todas as quantidades são zero.
"""

from dataclasses import dataclass
from decimal import Decimal

from maud.modules.operations.features.get_product_balance.schemas import ProductBalanceResponse
from maud.modules.operations.models import PolicyBalance
from maud.modules.policies.api import get_policy_by_product_code

QUANTITY_PLACES = 8


@dataclass(frozen=True)
class GetProductBalanceQuery:
    product_code: str


def execute(query: GetProductBalanceQuery) -> ProductBalanceResponse:
    # 1. Localizar a apólice pelo código compartilhado com a Glina.
    policy = get_policy_by_product_code(query.product_code)

    # 2. Ler a projeção corrente sem criar nem alterar dados.
    balance = PolicyBalance.objects.filter(policy_id=policy.id).first()
    if balance is None:
        zero = _decimal(Decimal(0))
        return ProductBalanceResponse(
            product_code=policy.product_code,
            issued_quantity=zero,
            glina_quantity=zero,
            reserved_quantity=zero,
            available_quantity=zero,
        )

    # 3. Devolver as quantidades com a precisão pública de cotas.
    return ProductBalanceResponse(
        product_code=policy.product_code,
        issued_quantity=_decimal(balance.issued_quantity),
        glina_quantity=_decimal(balance.glina_quantity),
        reserved_quantity=_decimal(balance.reserved_quantity),
        available_quantity=_decimal(balance.available_quantity),
    )


def _decimal(value: Decimal) -> str:
    return f"{value:.{QUANTITY_PLACES}f}"
