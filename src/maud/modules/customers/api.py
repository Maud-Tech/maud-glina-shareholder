"""Fachada pública do módulo customers: a ÚNICA coisa que outros módulos podem importar daqui.

Funções aqui recebem e devolvem tipos simples ou dataclasses do domain (nunca models do ORM).
Mudar uma assinatura deste arquivo é mudança de contrato entre frentes: combine antes.
"""

from dataclasses import dataclass
from uuid import UUID

from maud.modules.customers.domain.customer import CustomerType
from maud.modules.customers.models import Customer
from maud.shared.errors import NotFoundError


@dataclass(frozen=True, slots=True)
class CustomerInfo:
    id: UUID
    customer_type: str
    external_reference: str | None


def get_customer(customer_type: str, external_reference: str | None) -> CustomerInfo:
    """Resolve a Glina interna ou um cliente pela referência externa."""
    if customer_type == CustomerType.GLINA.value:
        customer = Customer.objects.filter(customer_type=CustomerType.GLINA.value).first()
    else:
        customer = Customer.objects.filter(
            customer_type=CustomerType.CLIENT.value,
            external_reference=external_reference,
        ).first()
    if customer is None:
        raise NotFoundError("Cliente não encontrado.", code="customer_not_found")
    return CustomerInfo(customer.id, customer.customer_type, customer.external_reference)
