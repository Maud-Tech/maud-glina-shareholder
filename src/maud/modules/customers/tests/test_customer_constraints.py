"""O banco recusa sozinho o que as regras do cliente proíbem (constraints de models.py)."""

import pytest
from django.db import IntegrityError, transaction

from maud.modules.customers.models import Customer

pytestmark = pytest.mark.django_db


def rejected(**fields: object) -> None:
    with pytest.raises(IntegrityError), transaction.atomic():
        Customer.objects.create(**fields)


def test_client_is_the_default_type() -> None:
    assert Customer.objects.create(external_reference="glina-1").customer_type == "CLIENT"


def test_duplicate_external_reference_is_rejected() -> None:
    Customer.objects.create(external_reference="glina-1")
    rejected(external_reference="glina-1")


@pytest.mark.parametrize("reference", [None, ""])
def test_client_without_external_reference_is_rejected(reference: str | None) -> None:
    rejected(customer_type="CLIENT", external_reference=reference)


def test_glina_is_stored_without_external_reference() -> None:
    glina = Customer.objects.create(customer_type="GLINA")
    assert glina.external_reference is None
    assert str(glina) == "Glina"


def test_glina_with_external_reference_is_rejected() -> None:
    rejected(customer_type="GLINA", external_reference="glina-1")


def test_second_glina_is_rejected() -> None:
    Customer.objects.create(customer_type="GLINA")
    rejected(customer_type="GLINA")


def test_unknown_type_is_rejected() -> None:
    rejected(customer_type="OTHER", external_reference="glina-1")
