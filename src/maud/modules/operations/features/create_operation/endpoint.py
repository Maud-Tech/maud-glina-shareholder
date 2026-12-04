"""POST /api/v1/operations."""

from typing import Annotated

from django.http import HttpRequest
from ninja import Header, Status

from maud.modules.operations.features.create_operation.handler import (
    CreateOperationCommand,
    execute,
)
from maud.modules.operations.features.create_operation.schemas import (
    CreateOperationRequest,
    OperationResponse,
)
from maud.modules.operations.router import router


@router.post("", response={201: OperationResponse}, summary="Criar operação")
def post_operation(
    request: HttpRequest,
    body: CreateOperationRequest,
    idempotency_key: Annotated[str, Header(alias="Idempotency-Key", max_length=200)],
) -> Status[OperationResponse]:
    result = execute(
        CreateOperationCommand(
            customer_type=body.customer_type,
            customer_external_reference=body.customer_external_reference,
            product_code=body.product_code,
            operation_type=body.operation_type,
            amount=body.amount,
            currency=body.currency,
            idempotency_key=idempotency_key,
        )
    )
    return Status(201, result)
