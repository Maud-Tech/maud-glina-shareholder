from datetime import date

import pytest

from maud.modules.holders.domain.holder import (
    MAX_EXTERNAL_REFERENCE_LENGTH,
    HolderPolicyStatus,
    validate_external_reference,
    validate_holder_policy_period,
)
from maud.shared.errors import DomainError

START = date(2026, 12, 1)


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


@pytest.mark.parametrize("status", [HolderPolicyStatus.ACTIVE, HolderPolicyStatus.SUSPENDED])
def test_open_relationship_has_no_end_date(status: HolderPolicyStatus) -> None:
    period = validate_holder_policy_period(start_date=START, end_date=None, status=status)
    assert period.end_date is None


def test_ended_relationship_on_its_start_day_is_accepted() -> None:
    period = validate_holder_policy_period(
        start_date=START, end_date=START, status=HolderPolicyStatus.ENDED
    )
    assert period.end_date == START


def test_end_date_before_start_is_rejected() -> None:
    with pytest.raises(DomainError) as error:
        validate_holder_policy_period(
            start_date=START, end_date=date(2026, 11, 30), status=HolderPolicyStatus.ENDED
        )
    assert error.value.code == "holder_policy_end_before_start"


def test_ended_relationship_without_end_date_is_rejected() -> None:
    with pytest.raises(DomainError) as error:
        validate_holder_policy_period(
            start_date=START, end_date=None, status=HolderPolicyStatus.ENDED
        )
    assert error.value.code == "holder_policy_end_date_required"


@pytest.mark.parametrize("status", [HolderPolicyStatus.ACTIVE, HolderPolicyStatus.SUSPENDED])
def test_open_relationship_with_end_date_is_rejected(status: HolderPolicyStatus) -> None:
    with pytest.raises(DomainError) as error:
        validate_holder_policy_period(start_date=START, end_date=date(2026, 12, 31), status=status)
    assert error.value.code == "holder_policy_end_date_not_allowed"
