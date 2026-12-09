import uuid
from datetime import UTC, datetime

import pytest

from maud.modules.customers.domain.customer import CustomerType
from maud.modules.customers.models import Customer
from maud.shared.testing import ApiClient

pytestmark = pytest.mark.django_db


def create_customer(reference: str, created_at: datetime) -> Customer:
    customer = Customer.objects.create(
        customer_type=CustomerType.CLIENT.value, external_reference=reference
    )
    Customer.objects.filter(id=customer.id).update(created_at=created_at)
    customer.refresh_from_db()
    return customer


def test_without_customers_the_list_is_empty(api: ApiClient) -> None:
    response = api.get("/customers")

    assert response.status_code == 200
    assert response.json() == []


def test_lists_customers_oldest_first_without_the_glina_row(api: ApiClient) -> None:
    newer = create_customer("glina-cus-000456", datetime(2026, 12, 9, 10, tzinfo=UTC))
    older = create_customer("glina-cus-000123", datetime(2026, 12, 8, 10, tzinfo=UTC))

    response = api.get("/customers")

    assert response.status_code == 200
    assert response.json() == [
        {
            "customer_id": str(older.id),
            "external_reference": "glina-cus-000123",
            "created_at": "2026-12-08T10:00:00Z",
        },
        {
            "customer_id": str(newer.id),
            "external_reference": "glina-cus-000456",
            "created_at": "2026-12-09T10:00:00Z",
        },
    ]
    assert Customer.objects.filter(customer_type=CustomerType.GLINA.value).exists()


def test_same_registration_time_is_ordered_by_id(api: ApiClient) -> None:
    moment = datetime(2026, 12, 8, 10, tzinfo=UTC)
    first = create_customer("glina-cus-b", moment)
    second = create_customer("glina-cus-a", moment)

    response = api.get("/customers")

    expected = sorted([first.id, second.id], key=uuid.UUID.__str__)
    assert [item["customer_id"] for item in response.json()] == [str(i) for i in expected]
