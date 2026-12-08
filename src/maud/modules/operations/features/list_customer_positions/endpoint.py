"""GET /api/v1/positions."""

from datetime import date

from django.http import HttpRequest
from ninja import Status

from maud.modules.operations.features.list_customer_positions.handler import (
    ListCustomerPositionsQuery,
    PositionQueryError,
    execute,
)
from maud.modules.operations.features.list_customer_positions.schemas import (
    PositionListItem,
    PositionQueryErrorResponse,
)
from maud.modules.operations.ports import PriceReadError
from maud.modules.operations.router import positions_router

DESCRIPTION = """Posição de um cliente da Glina por período: uma linha por dia e por apólice.

`customer_external_reference`, `start_date` e `end_date` são obrigatórios; as datas no formato
`AAAA-MM-DD`, podendo ser o mesmo dia, com intervalo máximo de 366 dias. Toda apólice em que o
cliente já teve movimento aparece em todos os dias, com zero quando não há nada.

Cada linha traz a quantidade total, reservada e disponível no fim do dia (UTC), o preço do dia lido
da gestão e o valor (`market_value` = quantidade × preço), exato, com todas as casas decimais."""


@positions_router.get(
    "",
    response={
        200: list[PositionListItem],
        400: PositionQueryErrorResponse,
        404: PositionQueryErrorResponse,
        503: PositionQueryErrorResponse,
    },
    summary="Consultar posição do cliente por período",
    description=DESCRIPTION,
)
def get_customer_positions(
    request: HttpRequest,
    customer_external_reference: str,
    start_date: date,
    end_date: date,
) -> list[PositionListItem] | Status[PositionQueryErrorResponse]:
    try:
        return execute(
            ListCustomerPositionsQuery(
                customer_external_reference=customer_external_reference,
                start_date=start_date,
                end_date=end_date,
            )
        )
    except PositionQueryError as error:
        return Status(400, PositionQueryErrorResponse(code=error.code, message=error.message))
    except PriceReadError:
        return Status(
            503,
            PositionQueryErrorResponse(
                code="price_unavailable", message="Preço indisponível na gestão."
            ),
        )
