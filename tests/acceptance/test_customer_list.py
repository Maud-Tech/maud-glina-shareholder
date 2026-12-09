"""Lista de clientes observada pelo Gateway."""

import pytest

from maud.shared.testing import ApiClient

pytestmark = pytest.mark.django_db


def test_gateway_sees_registered_customer_in_the_list(api: ApiClient) -> None:
    created = api.post(
        "/customers", {"external_reference": "glina-cus-000123"}, idempotency_key="list-1"
    )

    response = api.get("/customers")

    assert response.status_code == 200
    assert [(item["customer_id"], item["external_reference"]) for item in response.json()] == [
        (created.json()["customer_id"], "glina-cus-000123")
    ]
