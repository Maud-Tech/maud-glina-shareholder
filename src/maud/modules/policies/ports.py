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
