"""A Glina não cria operação em produto que a gestão diz não aceitar operações."""

import uuid
from decimal import Decimal
from typing import Any

import pytest
from django.utils import timezone

from maud.modules.customers.models import Customer
from maud.modules.operations.models import Operation, PolicyBalance
from maud.modules.policies.models import Policy
from maud.shared.testing import ApiClient

pytestmark = pytest.mark.django_db


def test_partner_cannot_create_operation_on_inactive_product(
    api: ApiClient, management_policy: Any
) -> None:
    policy = Policy.objects.create(
        management_policy_id=uuid.uuid4(),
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
    management_policy.blocked = {"202612000001": ("product_not_active",)}

    response = api.post(
        "/operations",
        {
            "customer_type": "CLIENT",
            "customer_external_reference": "glina-cus-000123",
            "product_code": "202612000001",
            "operation_type": 2,
            "amount": "1000.00",
            "currency": "USD",
        },
        idempotency_key="gateway-buy-blocked",
    )

    assert response.status_code == 422
    assert response.json()["code"] == "policy_not_accepting_operations"
    assert "product_not_active" in response.json()["message"]
    assert not Operation.objects.exists()
