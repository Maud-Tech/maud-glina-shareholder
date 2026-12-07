"""Schemas da consulta completa de operações."""

from datetime import date, datetime
from typing import Literal
from uuid import UUID

from ninja import Schema

OperationStatusFilter = Literal["RESERVED", "SETTLED", "CANCELED", "EXPIRED"]


class OperationPricingItem(Schema):
    pricing_id: UUID
    version: int
    unit_price: str
    price_reference_date: date
    quantity: str
    rounding_residual: str
    price_status: str
    is_default_price: bool
    reason: str
    created_at: datetime
    updated_at: datetime


class OperationListItem(Schema):
    operation_id: UUID
    operation_type: int
    customer_id: UUID
    customer_type: str
    customer_external_reference: str | None
    policy_id: UUID
    product_code: str
    policy_name: str
    status: str
    total_amount: str
    currency: str
    reserved_until: datetime | None
    trade_date: date
    settlement_date: date | None
    paid_amount: str | None
    paid_currency: str
    paid_at: datetime | None
    payment_reference: str | None
    cancellation_reason: str
    pricing_versions: list[OperationPricingItem]
    created_at: datetime
    updated_at: datetime


class OperationQueryErrorResponse(Schema):
    code: str
    message: str
