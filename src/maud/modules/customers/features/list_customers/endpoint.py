"""GET /api/v1/customers: lista de clientes chamada pelo Gateway."""

from django.http import HttpRequest

from maud.modules.customers.features.list_customers.handler import execute
from maud.modules.customers.features.list_customers.schemas import CustomerListItem
from maud.modules.customers.router import router


@router.get(
    "",
    response=list[CustomerListItem],
    summary="Listar clientes",
    description=(
        "Todos os clientes da Glina cadastrados no passivo, do mais antigo para o mais novo: "
        "id interno (`customer_id`), id do cliente na Glina (`external_reference`) e data do "
        "cadastro. A própria Glina não aparece. Sem cliente, a lista vem vazia."
    ),
)
def get_customers(request: HttpRequest) -> list[CustomerListItem]:
    return execute()
