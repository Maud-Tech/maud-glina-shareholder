"""O banco recusa sozinho o que as regras do titular proíbem (constraints de models.py)."""

import uuid
from datetime import date

import pytest
from django.db import IntegrityError, transaction

from maud.modules.customers.models import Customer
from maud.modules.holders.models import Holder, HolderPolicy
from maud.modules.policies.models import Policy

pytestmark = pytest.mark.django_db

START = date(2026, 12, 1)


def new_customer(reference: str = "glina-1") -> Customer:
    return Customer.objects.create(external_reference=reference)


def new_holder(reference: str | None = None) -> Holder:
    return Holder.objects.create(customer=new_customer(reference or uuid.uuid4().hex))


def new_policy() -> Policy:
    return Policy.objects.create(management_policy_id=uuid.uuid4())


def rejected(**fields: object) -> None:
    with pytest.raises(IntegrityError), transaction.atomic():
        HolderPolicy.objects.create(**fields)


def test_holder_gets_opaque_uuid_identifier() -> None:
    assert isinstance(new_holder().id, uuid.UUID)


def test_duplicate_external_reference_is_rejected() -> None:
    new_customer("glina-1")
    with pytest.raises(IntegrityError), transaction.atomic():
        new_customer("glina-1")


def test_empty_external_reference_is_rejected() -> None:
    with pytest.raises(IntegrityError), transaction.atomic():
        new_customer("")


def test_customer_has_only_one_holder() -> None:
    holder = new_holder()
    with pytest.raises(IntegrityError), transaction.atomic():
        Holder.objects.create(customer=holder.customer)


def test_every_table_records_creation_and_update_time() -> None:
    holder = new_holder()
    created, updated = holder.created_at, holder.updated_at

    holder.save()

    assert holder.created_at == created
    assert holder.updated_at > updated


def test_duplicate_management_policy_id_is_rejected() -> None:
    policy = new_policy()
    with pytest.raises(IntegrityError), transaction.atomic():
        Policy.objects.create(management_policy_id=policy.management_policy_id)


def test_end_date_before_start_is_rejected() -> None:
    rejected(
        holder=new_holder(),
        policy=new_policy(),
        start_date=START,
        end_date=date(2026, 11, 30),
        status="ENDED",
    )


def test_ended_relationship_without_end_date_is_rejected() -> None:
    rejected(holder=new_holder(), policy=new_policy(), start_date=START, status="ENDED")


@pytest.mark.parametrize("status", ["ACTIVE", "SUSPENDED"])
def test_open_relationship_with_end_date_is_rejected(status: str) -> None:
    rejected(
        holder=new_holder(),
        policy=new_policy(),
        start_date=START,
        end_date=date(2026, 12, 31),
        status=status,
    )


def test_second_open_relationship_with_same_policy_is_rejected() -> None:
    holder, policy = new_holder(), new_policy()
    HolderPolicy.objects.create(holder=holder, policy=policy, start_date=START)

    rejected(holder=holder, policy=policy, start_date=START, status="SUSPENDED")


def test_new_relationship_after_ended_one_is_accepted() -> None:
    holder, policy = new_holder(), new_policy()
    HolderPolicy.objects.create(
        holder=holder, policy=policy, start_date=START, end_date=date(2026, 12, 10), status="ENDED"
    )

    HolderPolicy.objects.create(holder=holder, policy=policy, start_date=date(2026, 12, 11))

    assert HolderPolicy.objects.filter(holder=holder, policy=policy).count() == 2


def test_same_holder_can_relate_to_several_policies() -> None:
    holder = new_holder()
    HolderPolicy.objects.create(holder=holder, policy=new_policy(), start_date=START)
    HolderPolicy.objects.create(holder=holder, policy=new_policy(), start_date=START)

    assert holder.policy_links.count() == 2
