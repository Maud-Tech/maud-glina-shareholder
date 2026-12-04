import uuid

import pytest
from django.db import DatabaseError, IntegrityError, transaction
from django.utils import timezone

from maud.modules.policies.models import Policy

pytestmark = pytest.mark.django_db


def policy_fields(**overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "management_policy_id": uuid.uuid4(),
        "product_code": "202612000001",
        "name": "Apólice A",
        "currency": "USD",
        "synced_at": timezone.now(),
    }
    fields.update(overrides)
    return fields


def test_policy_accepts_unique_twelve_digit_product_code() -> None:
    policy = Policy.objects.create(**policy_fields())
    assert policy.product_code == "202612000001"


@pytest.mark.parametrize("code", ["2026121", "20261200000A", "2026120000012"])
def test_policy_rejects_invalid_product_code(code: str) -> None:
    with pytest.raises(DatabaseError), transaction.atomic():
        Policy.objects.create(**policy_fields(product_code=code))


def test_duplicate_product_code_is_rejected() -> None:
    Policy.objects.create(**policy_fields())
    with pytest.raises(IntegrityError), transaction.atomic():
        Policy.objects.create(**policy_fields())
