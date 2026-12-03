"""Cadastro de cliente observado pelo Gateway."""

import pytest

from maud.modules.customers.models import Customer
from maud.shared.testing import ApiClient

pytestmark = pytest.mark.django_db


def test_gateway_registers_customer_and_receives_stable_customer_id(api: ApiClient) -> None:
    body = {"external_reference": "glina-cus-000123"}

    first = api.post("/customers", body, idempotency_key="gateway-customer-1")
    repeated = api.post("/customers", body, idempotency_key="gateway-customer-1")

    assert first.status_code == 201
    assert repeated.status_code == 201
    assert repeated.json() == first.json()
    customer = Customer.objects.get(external_reference=body["external_reference"])
    assert str(customer.id) == first.json()["customer_id"]
