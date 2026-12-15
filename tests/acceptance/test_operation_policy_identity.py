"""A operação expõe a mesma identidade de apólice usada pelo Management."""

from decimal import Decimal
from uuid import uuid4

import pytest
from django.utils import timezone

from maud.modules.customers.models import Customer
from maud.modules.operations.models import PolicyBalance
from maud.modules.policies.models import Policy
from maud.shared.testing import ApiClient

pytestmark = pytest.mark.django_db


def test_operations_never_expose_local_policy_id(api: ApiClient) -> None:
    policy = Policy.objects.create(
        management_policy_id=uuid4(),
        product_code="202612000001",
        name="Apólice A",
        currency="USD",
        synced_at=timezone.now(),
    )
    PolicyBalance.objects.create(
        policy=policy,
        issued_quantity=Decimal("1000"),
        glina_quantity=Decimal("1000"),
        reserved_quantity=Decimal("0"),
        available_quantity=Decimal("1000"),
    )
    Customer.objects.create(external_reference="glina-cus-000123")

    created = api.post(
        "/operations",
        {
            "customer_type": "CLIENT",
            "customer_external_reference": "glina-cus-000123",
            "product_code": "202612000001",
            "operation_type": 2,
            "amount": "1000.00",
            "currency": "USD",
        },
        idempotency_key="operation-policy-identity",
    )
    assert created.status_code == 201

    response = api.get("/operations", {"start_date": "2026-12-01", "end_date": "2026-12-31"})

    assert response.status_code == 200
    [operation] = response.json()
    assert operation["policy_id"] == str(policy.management_policy_id)
    assert operation["policy_id"] != str(policy.id)
