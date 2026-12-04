import uuid
from decimal import Decimal

import pytest
from django.db import IntegrityError, transaction
from django.utils import timezone

from maud.modules.customers.models import Customer
from maud.modules.operations.models import PolicyBalance, PositionBalance
from maud.modules.policies.models import Policy

pytestmark = pytest.mark.django_db


@pytest.fixture
def balances() -> tuple[PolicyBalance, PositionBalance]:
    glina = Customer.objects.get(customer_type="GLINA")
    client = Customer.objects.create(external_reference="client-constraints")
    policy = Policy.objects.create(
        management_policy_id=uuid.uuid4(),
        product_code="202612000001",
        name="Apólice A",
        currency="USD",
        synced_at=timezone.now(),
    )
    policy_balance = PolicyBalance.objects.create(
        policy=policy,
        issued_quantity=Decimal("100"),
        glina_quantity=Decimal("80"),
        reserved_quantity=Decimal("10"),
        available_quantity=Decimal("70"),
    )
    position = PositionBalance.objects.create(
        customer=client,
        policy=policy,
        quantity=Decimal("20"),
        reserved_quantity=Decimal("5"),
        available_quantity=Decimal("15"),
    )
    assert glina.customer_type == "GLINA"
    return policy_balance, position


def test_balances_accept_consistent_available_quantities(
    balances: tuple[PolicyBalance, PositionBalance],
) -> None:
    policy, position = balances
    assert policy.available_quantity == Decimal("70")
    assert position.available_quantity == Decimal("15")


def test_policy_balance_rejects_inconsistent_available_quantity(
    balances: tuple[PolicyBalance, PositionBalance],
) -> None:
    policy, _ = balances
    policy.available_quantity = Decimal("71")
    with pytest.raises(IntegrityError), transaction.atomic():
        policy.save()


def test_position_balance_rejects_reservation_above_quantity(
    balances: tuple[PolicyBalance, PositionBalance],
) -> None:
    _, position = balances
    position.reserved_quantity = Decimal("21")
    position.available_quantity = Decimal("-1")
    with pytest.raises(IntegrityError), transaction.atomic():
        position.save()
