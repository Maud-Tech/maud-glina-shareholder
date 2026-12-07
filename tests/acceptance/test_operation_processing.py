"""Ciclo das quatro operações observado pelo Gateway."""

import uuid
from decimal import Decimal

import pytest
from django.utils import timezone

from maud.modules.customers.models import Customer
from maud.modules.operations.models import PolicyBalance, PositionBalance
from maud.modules.policies.models import Policy
from maud.shared.testing import ApiClient

pytestmark = pytest.mark.django_db


def setup_policy() -> tuple[Policy, PolicyBalance]:
    policy = Policy.objects.create(
        management_policy_id=uuid.uuid4(),
        product_code="202612000001",
        name="Apólice A",
        currency="USD",
        synced_at=timezone.now(),
    )
    balance = PolicyBalance.objects.create(
        policy=policy,
        issued_quantity=Decimal("1000"),
        glina_quantity=Decimal("1000"),
        reserved_quantity=Decimal("0"),
        available_quantity=Decimal("1000"),
    )
    return policy, balance


def operation_body(operation_type: int, customer_type: str, reference: str | None) -> dict:
    return {
        "customer_type": customer_type,
        "customer_external_reference": reference,
        "product_code": "202612000001",
        "operation_type": operation_type,
        "amount": "1000.00",
        "currency": "USD",
    }


def settle_body(reference: str) -> dict:
    return {
        "action": 1,
        "paid_amount": "1000.00",
        "currency": "USD",
        "paid_at": timezone.now().isoformat(),
        "payment_reference": reference,
    }


def test_partner_creates_and_settles_buy_through_api(api: ApiClient) -> None:
    policy, balance = setup_policy()
    customer = Customer.objects.create(external_reference="glina-cus-000123")

    created = api.post(
        "/operations",
        operation_body(2, "CLIENT", customer.external_reference),
        idempotency_key="gateway-buy-create",
    )
    assert created.status_code == 201
    balance.refresh_from_db()
    assert balance.reserved_quantity == Decimal("100")

    settled = api.post(
        f"/operations/{created.json()['operation_id']}/status",
        settle_body("gateway-payment-buy"),
        idempotency_key="gateway-buy-settle",
    )
    assert settled.status_code == 200
    balance.refresh_from_db()
    position = PositionBalance.objects.get(customer=customer, policy=policy)
    assert balance.glina_quantity == Decimal("900")
    assert balance.reserved_quantity == 0
    assert position.quantity == Decimal("100")


def test_partner_creates_and_cancels_sell_through_api(api: ApiClient) -> None:
    policy, balance = setup_policy()
    customer = Customer.objects.create(external_reference="glina-cus-000123")
    balance.glina_quantity = Decimal("800")
    balance.available_quantity = Decimal("800")
    balance.save(update_fields=["glina_quantity", "available_quantity", "updated_at"])
    position = PositionBalance.objects.create(
        customer=customer,
        policy=policy,
        quantity=Decimal("200"),
        available_quantity=Decimal("200"),
    )

    created = api.post(
        "/operations",
        operation_body(3, "CLIENT", customer.external_reference),
        idempotency_key="gateway-sell-create",
    )
    canceled = api.post(
        f"/operations/{created.json()['operation_id']}/status",
        {"action": 0, "reason": "Cliente desistiu"},
        idempotency_key="gateway-sell-cancel",
    )
    assert created.status_code == 201
    assert canceled.status_code == 200
    position.refresh_from_db()
    assert position.quantity == Decimal("200")
    assert position.reserved_quantity == 0


def test_partner_settles_glina_contribution_and_redemption_through_api(
    api: ApiClient,
) -> None:
    _, balance = setup_policy()

    contribution = api.post(
        "/operations",
        operation_body(0, "GLINA", None),
        idempotency_key="gateway-contribution-create",
    )
    contribution_settled = api.post(
        f"/operations/{contribution.json()['operation_id']}/status",
        settle_body("gateway-payment-contribution"),
        idempotency_key="gateway-contribution-settle",
    )
    assert contribution_settled.status_code == 200
    balance.refresh_from_db()
    assert balance.issued_quantity == Decimal("1100")

    redemption = api.post(
        "/operations",
        operation_body(1, "GLINA", None),
        idempotency_key="gateway-redemption-create",
    )
    redemption_settled = api.post(
        f"/operations/{redemption.json()['operation_id']}/status",
        settle_body("gateway-payment-redemption"),
        idempotency_key="gateway-redemption-settle",
    )
    assert redemption_settled.status_code == 200
    balance.refresh_from_db()
    assert balance.issued_quantity == Decimal("1000")
    assert balance.glina_quantity == Decimal("1000")


def test_partner_settles_client_redemption_through_api(api: ApiClient) -> None:
    policy, balance = setup_policy()
    customer = Customer.objects.create(external_reference="glina-cus-000123")
    balance.glina_quantity = Decimal("800")
    balance.available_quantity = Decimal("800")
    balance.save(update_fields=["glina_quantity", "available_quantity", "updated_at"])
    position = PositionBalance.objects.create(
        customer=customer,
        policy=policy,
        quantity=Decimal("200"),
        available_quantity=Decimal("200"),
    )

    redemption = api.post(
        "/operations",
        operation_body(1, "CLIENT", customer.external_reference),
        idempotency_key="gateway-client-redemption-create",
    )
    settled = api.post(
        f"/operations/{redemption.json()['operation_id']}/status",
        settle_body("gateway-payment-client-redemption"),
        idempotency_key="gateway-client-redemption-settle",
    )
    assert settled.status_code == 200
    balance.refresh_from_db()
    position.refresh_from_db()
    assert balance.issued_quantity == Decimal("900")
    assert balance.glina_quantity == Decimal("800")
    assert position.quantity == Decimal("100")
