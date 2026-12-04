"""POST /api/v1/operations/{operation_id}/status."""

from typing import Annotated
from uuid import UUID

from django.http import HttpRequest
from ninja import Header

from maud.modules.operations.features.change_operation_status.handler import (
    ChangeOperationStatusCommand,
    execute,
)
from maud.modules.operations.features.change_operation_status.schemas import (
    ChangeOperationStatusRequest,
    OperationStatusResponse,
)
from maud.modules.operations.router import router


@router.post(
    "/{operation_id}/status",
    response={200: OperationStatusResponse},
    summary="Liquidar ou cancelar operação",
)
def post_operation_status(
    request: HttpRequest,
    operation_id: UUID,
    body: ChangeOperationStatusRequest,
    idempotency_key: Annotated[str, Header(alias="Idempotency-Key", max_length=200)],
) -> OperationStatusResponse:
    return execute(
        ChangeOperationStatusCommand(
            operation_id=operation_id,
            action=body.action,
            idempotency_key=idempotency_key,
            paid_amount=body.paid_amount,
            currency=body.currency,
            paid_at=body.paid_at,
            payment_reference=body.payment_reference,
            reason=body.reason,
        )
    )
