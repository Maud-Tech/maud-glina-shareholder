"""Aportes e resgates de um dia do roteiro de teste de processamento. Slice de COMANDO (só linha
de comando, só para teste).

Serve ao teste gestão x mcore (`local-test/PROCESSING-TEST.md` na gestão): os aportes e
resgates da Glina nascem aqui e chegam à gestão pelo caminho real (outbox).

Passo a passo, para cada aporte/resgate do dia D no roteiro:
    1. com o relógio parado em D, cria a operação da Glina (`create_operation`), com o preço
       que a gestão dá para D
    2. liquida (`change_operation_status`) pago em D, no valor total; a liquidação grava no
       outbox a entrega à gestão, como em produção

Relógio parado só existe aqui (teste); em produção os dias passam de verdade.
Rodar de novo não duplica: as chaves idempotentes são fixas por produto, dia e posição no roteiro.

Erros: os `code` das duas slices (ex.: 422 policy_not_accepting_operations).
"""

from dataclasses import dataclass
from datetime import UTC, date, datetime, time
from decimal import Decimal

from maud.modules.operations.domain.operation import (
    CustomerType,
    OperationAction,
    OperationType,
)
from maud.modules.operations.features.change_operation_status.handler import (
    ChangeOperationStatusCommand,
)
from maud.modules.operations.features.change_operation_status.handler import (
    execute as change_operation_status,
)
from maud.modules.operations.features.create_operation.handler import CreateOperationCommand
from maud.modules.operations.features.create_operation.handler import (
    execute as create_operation,
)
from maud.shared.clock import FixedClock, use_clock

SCENARIO_TIME = time(12, 0)
TYPES = {"CONTRIBUTION": OperationType.CONTRIBUTION, "REDEMPTION": OperationType.REDEMPTION}


@dataclass(frozen=True)
class ScenarioCapitalMovement:
    position: int
    on: date
    type: str
    amount: Decimal


@dataclass(frozen=True)
class SettledMovement:
    type: str
    amount: Decimal
    quantity: Decimal
    unit_price: Decimal
    price_reference_date: date
    is_default_price: bool


def execute(
    product_code: str, currency: str, movements: tuple[ScenarioCapitalMovement, ...], on: date
) -> tuple[SettledMovement, ...]:
    moment = datetime.combine(on, SCENARIO_TIME, tzinfo=UTC)
    settled = []
    with use_clock(FixedClock(moment)):
        for item in movements:
            if item.on != on:
                continue
            key = f"scenario:{product_code}:{on.isoformat()}:{item.position}"
            # 1. Cria com o preço que a gestão dá para D
            created = create_operation(
                CreateOperationCommand(
                    customer_type=CustomerType.GLINA,
                    customer_external_reference=None,
                    product_code=product_code,
                    operation_type=TYPES[item.type],
                    amount=item.amount,
                    currency=currency,
                    idempotency_key=f"{key}:create",
                )
            )
            # 2. Liquida pago em D (o outbox entrega à gestão)
            change_operation_status(
                ChangeOperationStatusCommand(
                    operation_id=created.operation_id,
                    action=OperationAction.SETTLE,
                    idempotency_key=f"{key}:settle",
                    paid_amount=item.amount,
                    currency=currency,
                    paid_at=moment,
                    payment_reference=f"ROTEIRO-{product_code}-{on.isoformat()}-{item.position}",
                )
            )
            settled.append(
                SettledMovement(
                    type=item.type,
                    amount=item.amount,
                    quantity=created.quantity,
                    unit_price=created.unit_price,
                    price_reference_date=created.price_reference_date,
                    is_default_price=created.is_default_price,
                )
            )
    return tuple(settled)
