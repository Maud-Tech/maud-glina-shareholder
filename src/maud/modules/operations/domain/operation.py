"""Regras puras da boleta. Sem Django, sem banco.

Uma boleta por operação. Os números do tipo são os mesmos do contrato com a Glina
(`POST /api/v1/operations`).
"""

from enum import IntEnum, StrEnum


class OperationType(IntEnum):
    """Tipo da boleta, com os números do contrato: 0 aporte, 1 resgate, 2 compra, 3 venda."""

    CONTRIBUTION = 0
    REDEMPTION = 1
    BUY = 2
    SELL = 3


class OperationStatus(StrEnum):
    """O clique do cliente cria a boleta reservada; depois ela é cancelada, liquidada ou expira."""

    RESERVED = "RESERVED"
    CANCELED = "CANCELED"
    SETTLED = "SETTLED"
    EXPIRED = "EXPIRED"


class LotMethod(StrEnum):
    """Como a venda escolhe a cautela de onde sai. FIFO é um dos jeitos; outros entram aqui."""

    FIFO = "FIFO"
    CHOSEN = "CHOSEN"  # a venda aponta a cautela (`opening_operation`)
