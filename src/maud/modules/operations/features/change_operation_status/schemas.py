"""Schemas da mudança de status."""

from datetime import datetime
from decimal import Decimal
from uuid import UUID

from ninja import Schema


class ChangeOperationStatusRequest(Schema):
    action: int
    paid_amount: Decimal | None = None
    currency: str | None = None
    paid_at: datetime | None = None
    payment_reference: str | None = None
    reason: str = ""


class OperationStatusResponse(Schema):
    operation_id: UUID
    status: str
