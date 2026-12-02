"""O banco recusa sozinho o que as regras da apólice e do preço proíbem (constraints)."""

import uuid
from datetime import date, datetime
from decimal import Decimal

import pytest
from django.db import IntegrityError, transaction

from maud.modules.policies.models import Policy, PolicyPrice

pytestmark = pytest.mark.django_db

SYNCED_AT = datetime.fromisoformat("2026-12-02T09:00:00+00:00")
PRICE_DATE = date(2026, 12, 1)


def new_policy(total_pieces: str = "1000") -> Policy:
    return Policy.objects.create(
        management_policy_id=uuid.uuid4(), total_pieces=Decimal(total_pieces), synced_at=SYNCED_AT
    )


def new_price(policy: Policy, version: int = 1, unit_price: str = "100") -> PolicyPrice:
    return PolicyPrice.objects.create(
        policy=policy, price_date=PRICE_DATE, unit_price=Decimal(unit_price), version=version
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


def test_new_version_of_same_date_is_accepted() -> None:
    policy = new_policy()
    new_price(policy, version=1)
    new_price(policy, version=2, unit_price="101")

    assert policy.prices.count() == 2


def test_same_date_and_version_twice_is_rejected() -> None:
    policy = new_policy()
    new_price(policy)
    with pytest.raises(IntegrityError), transaction.atomic():
        new_price(policy, unit_price="101")


@pytest.mark.parametrize(("version", "unit_price"), [(0, "100"), (1, "0"), (1, "-1")])
def test_price_with_invalid_version_or_value_is_rejected(version: int, unit_price: str) -> None:
    with pytest.raises(IntegrityError), transaction.atomic():
        new_price(new_policy(), version=version, unit_price=unit_price)
