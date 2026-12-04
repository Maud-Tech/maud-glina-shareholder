"""Schemas do POST /operations."""

from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from ninja import Schema

from maud.modules.operations.domain.operation import CustomerType, OperationType


class CreateOperationRequest(Schema):
    customer_type: CustomerType
    customer_external_reference: str | None = None
    product_code: str
    operation_type: OperationType
    amount: Decimal
    currency: str


class OperationResponse(Schema):
    operation_id: UUID
    status: str
    quantity: Decimal
    unit_price: Decimal
    price_reference_date: date
    price_status: str
    is_default_price: bool
    reserved_until: datetime | None
