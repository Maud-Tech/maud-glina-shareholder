"""GET /api/v1/products/{product_code}/balance."""

from django.http import HttpRequest

from maud.modules.operations.features.get_product_balance.handler import (
    GetProductBalanceQuery,
    execute,
)
from maud.modules.operations.features.get_product_balance.schemas import (
    ProductBalanceErrorResponse,
    ProductBalanceResponse,
)
from maud.modules.operations.router import product_balances_router

DESCRIPTION = """Saldo corrente do produto controlado pelo passivo.

`issued_quantity` é o total emitido; `glina_quantity`, o estoque ainda pertencente à Glina;
`reserved_quantity`, a parte desse estoque presa em compras ainda abertas; e
`available_quantity`, a quantidade que ainda pode ser vendida (`glina_quantity` menos
`reserved_quantity`). Produto sem movimentação devolve todas as quantidades zeradas."""


@product_balances_router.get(
    "/{product_code}/balance",
    response={
        200: ProductBalanceResponse,
        404: ProductBalanceErrorResponse,
        422: ProductBalanceErrorResponse,
    },
    summary="Consultar saldo disponível do produto",
    description=DESCRIPTION,
)
def get_product_balance(request: HttpRequest, product_code: str) -> ProductBalanceResponse:
    return execute(GetProductBalanceQuery(product_code=product_code))
