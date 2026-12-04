"""Resposta da reprecificação interna."""

from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel


class RepriceOperationResponse(BaseModel):
    operation_id: UUID
    pricing_version: int
    previous_quantity: Decimal
    quantity: Decimal
