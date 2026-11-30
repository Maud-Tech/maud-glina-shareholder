import pytest

from maud.modules.customers.domain.customer import (
    MAX_EXTERNAL_REFERENCE_LENGTH,
    validate_external_reference,
)
from maud.shared.errors import DomainError


def test_external_reference_is_trimmed() -> None:
    assert validate_external_reference("  glina-123 ") == "glina-123"


@pytest.mark.parametrize("empty", ["", "   "])
def test_external_reference_is_required(empty: str) -> None:
    with pytest.raises(DomainError) as error:
        validate_external_reference(empty)
    assert error.value.code == "external_reference_required"


def test_external_reference_too_long_is_rejected() -> None:
    with pytest.raises(DomainError) as error:
        validate_external_reference("x" * (MAX_EXTERNAL_REFERENCE_LENGTH + 1))
    assert error.value.code == "external_reference_too_long"
