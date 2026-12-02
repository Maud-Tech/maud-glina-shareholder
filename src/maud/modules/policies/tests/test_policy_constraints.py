"""O banco recusa sozinho o que as regras da apólice proíbem (constraints de models.py)."""

import uuid
from datetime import datetime
from decimal import Decimal

import pytest
from django.db import IntegrityError, transaction

from maud.modules.policies.models import Policy

pytestmark = pytest.mark.django_db

SYNCED_AT = datetime.fromisoformat("2026-12-02T09:00:00+00:00")


def new_policy(total_pieces: str = "1000") -> Policy:
    return Policy.objects.create(
        management_policy_id=uuid.uuid4(), total_pieces=Decimal(total_pieces), synced_at=SYNCED_AT
    )


def test_duplicate_management_policy_id_is_rejected() -> None:
    policy = new_policy()
    with pytest.raises(IntegrityError), transaction.atomic():
        Policy.objects.create(
            management_policy_id=policy.management_policy_id,
            total_pieces=Decimal("1"),
            synced_at=SYNCED_AT,
        )


@pytest.mark.parametrize("total_pieces", ["0", "-1"])
def test_policy_without_positive_total_pieces_is_rejected(total_pieces: str) -> None:
    with pytest.raises(IntegrityError), transaction.atomic():
        new_policy(total_pieces)
