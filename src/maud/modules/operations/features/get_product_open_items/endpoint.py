"""GET /api/v1/products/{product_code}/open-items."""

from django.http import HttpRequest

from maud.modules.operations.features.get_product_open_items.handler import (
    GetProductOpenItemsQuery,
    execute,
)
from maud.modules.operations.features.get_product_open_items.schemas import (
    ProductOpenItemsErrorResponse,
    ProductOpenItemsResponse,
)
from maud.modules.operations.router import product_balances_router

DESCRIPTION = """O que está em aberto no produto e impede suspender, encerrar ou vencer a apólice.

Traz sempre as três partes, para quem recusar poder citar tudo de uma vez:
- `pending_operations`: operações aguardando liquidação (`RESERVED`), de qualquer tipo;
- `customer_positions`: clientes com quantidade ou reserva maior que zero, e as somas;
- `glina_inventory`: estoque da própria Glina.

`has_open_items=true` quando qualquer uma das três não está zerada. Produto que o passivo nunca
viu devolve tudo zerado. Quantidades com 8 casas."""


@product_balances_router.get(
    "/{product_code}/open-items",
    response={200: ProductOpenItemsResponse, 422: ProductOpenItemsErrorResponse},
    summary="Consultar o que está em aberto no produto",
    description=DESCRIPTION,
)
def get_product_open_items(request: HttpRequest, product_code: str) -> ProductOpenItemsResponse:
    return execute(GetProductOpenItemsQuery(product_code=product_code))
