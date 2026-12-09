"""Contrato da lista de clientes da Glina."""

from datetime import datetime
from uuid import UUID

from ninja import Schema


class CustomerListItem(Schema):
    customer_id: UUID
    external_reference: str
    created_at: datetime
