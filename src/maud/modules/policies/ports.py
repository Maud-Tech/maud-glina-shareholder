"""Porta de leitura da identidade da apólice no app de gestão."""

from dataclasses import dataclass
from typing import Protocol
from uuid import UUID


class PolicyReadError(Exception):
    """A gestão não entregou uma identidade de apólice válida."""


@dataclass(frozen=True, slots=True)
class PolicySource:
    management_policy_id: UUID
    product_code: str
    name: str
    currency: str
    # Se o produto aceita operações agora, segundo a gestão. `None`: a gestão não informou, e
    # quem decide operar trata como "não aceita" (nunca libera por falta de informação).
    accepts_operations: bool | None = None
    # Códigos da gestão que explicam o bloqueio (ex.: `product_not_active`, `policy_expired`).
    operation_blockers: tuple[str, ...] = ()


class PolicyReader(Protocol):
    def get_by_product_code(self, product_code: str) -> PolicySource | None: ...


_reader: PolicyReader | None = None


def configure_policy_reader(reader: PolicyReader) -> None:
    global _reader
    _reader = reader


def get_policy_reader() -> PolicyReader:
    if _reader is None:
        raise RuntimeError("PolicyReader não configurado")
    return _reader
