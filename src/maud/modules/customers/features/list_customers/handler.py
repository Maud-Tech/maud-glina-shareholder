"""Listar os clientes da Glina cadastrados no passivo.

Consulta somente leitura. Só clientes (`CLIENT`): a linha da própria Glina é interna e não sai.
Ordem: cadastro mais antigo primeiro (empate pelo id), estável entre chamadas.
"""

from maud.modules.customers.domain.customer import CustomerType
from maud.modules.customers.features.list_customers.schemas import CustomerListItem
from maud.modules.customers.models import Customer


def execute() -> list[CustomerListItem]:
    customers = Customer.objects.filter(customer_type=CustomerType.CLIENT.value).order_by(
        "created_at", "id"
    )
    return [
        CustomerListItem(
            customer_id=customer.id,
            external_reference=customer.external_reference or "",
            created_at=customer.created_at,
        )
        for customer in customers
    ]
