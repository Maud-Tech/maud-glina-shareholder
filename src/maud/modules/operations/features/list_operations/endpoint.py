"""GET /api/v1/operations."""

from datetime import date

from django.http import HttpRequest
from ninja import Status

from maud.modules.operations.features.list_operations.handler import (
    ListOperationsQuery,
    OperationQueryError,
    execute,
)
from maud.modules.operations.features.list_operations.schemas import (
    OperationListItem,
    OperationQueryErrorResponse,
    OperationStatusFilter,
)
from maud.modules.operations.router import router

DESCRIPTION = """Lista operações completas em um período inclusivo de `trade_date`.

`start_date` e `end_date` são obrigatórios, no formato `AAAA-MM-DD`, e o intervalo máximo é de
366 dias. Os filtros por cliente, código do produto e status são opcionais e cumulativos.

Cada operação traz seus dados financeiros, liquidação ou cancelamento e todas as versões de
precificação em ordem crescente. A versão de maior número é a vigente."""


@router.get(
    "",
    response={200: list[OperationListItem], 400: OperationQueryErrorResponse},
    summary="Listar operações completas",
    description=DESCRIPTION,
)
def get_operations(
    request: HttpRequest,
    start_date: date,
    end_date: date,
    customer_external_reference: str | None = None,
    product_code: str | None = None,
    status: OperationStatusFilter | None = None,
) -> list[OperationListItem] | Status[OperationQueryErrorResponse]:
    try:
        return execute(
            ListOperationsQuery(
                start_date=start_date,
                end_date=end_date,
                customer_external_reference=customer_external_reference,
                product_code=product_code,
                status=status,
            )
        )
    except OperationQueryError as error:
        return Status(400, OperationQueryErrorResponse(code=error.code, message=error.message))
