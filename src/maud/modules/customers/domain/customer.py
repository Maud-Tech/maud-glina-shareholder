"""Regras puras do cliente. Sem Django, sem banco.

Da Glina a Maud só recebe o id do cliente lá (referência externa). Nenhum dado pessoal.
A própria Glina também é um cliente, de tipo `GLINA`: é a dona das apólices antes da venda.
"""

from enum import StrEnum

from maud.shared.errors import DomainError

MAX_EXTERNAL_REFERENCE_LENGTH = 255


class CustomerType(StrEnum):
    """Tipo do cliente: cliente da Glina ou a própria Glina (uma só)."""

    CLIENT = "CLIENT"
    GLINA = "GLINA"


def validate_external_reference(raw: str) -> str:
    """Referência externa sem espaços nas pontas. Obrigatória e com tamanho máximo."""
    clean = raw.strip()
    if not clean:
        raise DomainError(
            "A referência externa da Glina é obrigatória.", code="external_reference_required"
        )
    if len(clean) > MAX_EXTERNAL_REFERENCE_LENGTH:
        raise DomainError(
            f"A referência externa passa de {MAX_EXTERNAL_REFERENCE_LENGTH} caracteres.",
            code="external_reference_too_long",
        )
    return clean
