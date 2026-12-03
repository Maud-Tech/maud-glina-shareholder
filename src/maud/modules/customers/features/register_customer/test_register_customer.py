from concurrent.futures import ThreadPoolExecutor

import pytest
from django.db import close_old_connections

from maud.modules.customers.apps import ensure_glina_customer
from maud.modules.customers.domain.customer import CustomerType
from maud.modules.customers.features.register_customer.handler import (
    RegisterCustomerCommand,
    execute,
)
from maud.modules.customers.models import Customer
from maud.shared.testing import ApiClient

pytestmark = pytest.mark.django_db


def test_database_setup_creates_single_glina_customer() -> None:
    Customer.objects.filter(customer_type=CustomerType.GLINA.value).delete()

    ensure_glina_customer()

    glina = Customer.objects.get(customer_type=CustomerType.GLINA.value)
    assert glina.external_reference is None


def test_database_setup_keeps_existing_glina_customer() -> None:
    existing = Customer.objects.get(customer_type=CustomerType.GLINA.value)

    ensure_glina_customer()

    assert Customer.objects.get(customer_type=CustomerType.GLINA.value).id == existing.id
    assert Customer.objects.filter(customer_type=CustomerType.GLINA.value).count() == 1


def test_customer_is_registered_with_external_reference(api: ApiClient) -> None:
    response = api.post("/customers", {"external_reference": "glina-cus-000123"})

    assert response.status_code == 201
    customer = Customer.objects.get(external_reference="glina-cus-000123")
    assert response.json() == {
        "customer_id": str(customer.id),
        "external_reference": "glina-cus-000123",
    }
    assert customer.customer_type == CustomerType.CLIENT.value


def test_customer_reference_is_trimmed_before_saving(api: ApiClient) -> None:
    response = api.post("/customers", {"external_reference": "  glina-cus-000123  "})

    assert response.status_code == 201
    assert response.json()["external_reference"] == "glina-cus-000123"
    assert Customer.objects.filter(external_reference="glina-cus-000123").exists()


def test_empty_customer_reference_is_rejected_with_422(api: ApiClient) -> None:
    response = api.post("/customers", {"external_reference": "   "})

    assert response.status_code == 422
    assert response.json()["code"] == "external_reference_required"


def test_customer_reference_above_limit_is_rejected_with_422(api: ApiClient) -> None:
    response = api.post("/customers", {"external_reference": "x" * 256})

    assert response.status_code == 422
    assert response.json()["code"] == "external_reference_too_long"


def test_repeated_request_with_same_key_returns_same_customer(api: ApiClient) -> None:
    body = {"external_reference": "glina-cus-000123"}

    first = api.post("/customers", body, idempotency_key="customer-1")
    repeated = api.post("/customers", body, idempotency_key="customer-1")

    assert repeated.status_code == 201
    assert repeated.json() == first.json()
    assert Customer.objects.filter(customer_type=CustomerType.CLIENT.value).count() == 1


def test_reused_key_with_different_reference_is_rejected_with_409(api: ApiClient) -> None:
    api.post(
        "/customers",
        {"external_reference": "glina-cus-000123"},
        idempotency_key="customer-1",
    )

    response = api.post(
        "/customers",
        {"external_reference": "glina-cus-000456"},
        idempotency_key="customer-1",
    )

    assert response.status_code == 409
    assert response.json()["code"] == "idempotency_key_reused"


def test_existing_reference_with_different_key_is_rejected_with_409(api: ApiClient) -> None:
    body = {"external_reference": "glina-cus-000123"}
    created = api.post("/customers", body, idempotency_key="customer-1")

    response = api.post("/customers", body, idempotency_key="customer-2")

    assert response.status_code == 409
    assert response.json()["code"] == "customer_already_registered"
    assert response.json()["customer_id"] == created.json()["customer_id"]
    assert response.json()["external_reference"] == "glina-cus-000123"


@pytest.mark.django_db(transaction=True)
def test_parallel_registration_of_same_reference_creates_one_customer() -> None:
    def register(key: str) -> tuple[bool, str]:
        close_old_connections()
        try:
            result = execute(RegisterCustomerCommand("glina-cus-000123", key))
            return result.created, str(result.customer_id)
        finally:
            close_old_connections()

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(register, ("customer-1", "customer-2")))

    assert sorted(created for created, _ in results) == [False, True]
    assert len({customer_id for _, customer_id in results}) == 1
    assert Customer.objects.filter(external_reference="glina-cus-000123").count() == 1
