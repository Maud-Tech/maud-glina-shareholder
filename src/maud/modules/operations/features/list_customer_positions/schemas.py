"""Schemas da consulta de posição do cliente por período."""

from datetime import date
from uuid import UUID

from ninja import Schema


class PositionListItem(Schema):
    position_id: UUID | None
    position_date: date
    customer_external_reference: str
    product_code: str
    policy_name: str
    quantity: str
    reserved_quantity: str
    available_quantity: str
    unit_price: str
    currency: str
    price_reference_date: date
    price_status: str
    is_default_price: bool
    market_value: str


class PositionQueryErrorResponse(Schema):
    code: str
    message: str
