"""POST /api/v1/customers: cadastro interno chamado pelo Gateway."""

from typing import Annotated

from django.http import HttpRequest
from ninja import Header, Status

from maud.modules.customers.features.register_customer.handler import (
    RegisterCustomerCommand,
    execute,
)
from maud.modules.customers.features.register_customer.schemas import (
    CustomerAlreadyRegisteredResponse,
    CustomerResponse,
    RegisterCustomerRequest,
)
from maud.modules.customers.router import router


@router.post(
    "",
    response={201: CustomerResponse, 409: CustomerAlreadyRegisteredResponse},
    summary="Cadastrar cliente",
)
def post_customer(
    request: HttpRequest,
    body: RegisterCustomerRequest,
    idempotency_key: Annotated[str, Header(alias="Idempotency-Key", max_length=200)],
) -> Status[CustomerResponse] | Status[CustomerAlreadyRegisteredResponse]:
    result = execute(RegisterCustomerCommand(body.external_reference, idempotency_key))
    if result.created:
        return Status(
            201,
            CustomerResponse(
                customer_id=result.customer_id,
                external_reference=result.external_reference,
            ),
        )
    return Status(
        409,
        CustomerAlreadyRegisteredResponse(
            customer_id=result.customer_id,
            external_reference=result.external_reference,
        ),
    )
