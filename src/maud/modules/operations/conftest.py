import uuid
from collections.abc import Iterator
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Any

import pytest
from django.apps import apps
from django.utils import timezone

from maud.modules.operations.models import PolicyBalance, PositionBalance
from maud.modules.operations.ports import PolicyPriceStatus, PriceQuote
from maud.modules.policies.api import PolicyReader, configure_policy_reader
from maud.modules.policies.ports import PolicySource, get_policy_reader
from maud.shared.clock import FixedClock, use_clock

NOW = datetime(2026, 12, 4, 12, tzinfo=UTC)


class StaticPriceReader:
    def __init__(
        self,
        price: Decimal,
        status: PolicyPriceStatus = PolicyPriceStatus.FINAL,
        is_default: bool = False,
    ) -> None:
        self.price = price
        self.status = status
        self.is_default = is_default

    def get_price(self, *, product_code: str, currency: str, on: date) -> PriceQuote:
        return PriceQuote(self.price, currency, on, self.status, self.is_default)

    def get_daily_prices(
        self, *, product_code: str, currency: str, start_date: date, end_date: date
    ) -> dict[date, PriceQuote]:
        days = (end_date - start_date).days + 1
        return {
            on: self.get_price(product_code=product_code, currency=currency, on=on)
            for on in (start_date + timedelta(days=offset) for offset in range(days))
        }


class LocalPoliciesAcceptOperations:
    """Gestão de mentira: as apólices gravadas pelo próprio teste aceitam operações."""

    def get_by_product_code(self, product_code: str) -> PolicySource | None:
        Policy = apps.get_model("policies", "Policy")
        policy = Policy.objects.filter(product_code=product_code).first()
        if policy is None:
            return None
        return PolicySource(
            policy.management_policy_id,
            policy.product_code,
            policy.name,
            policy.currency,
            accepts_operations=True,
        )


@pytest.fixture(autouse=True)
def management_accepts_operations() -> Iterator[None]:
    """Criar operação consulta a gestão; nos testes do módulo, sem rede."""
    previous: PolicyReader | None
    try:
        previous = get_policy_reader()
    except RuntimeError:
        previous = None
    configure_policy_reader(LocalPoliciesAcceptOperations())
    yield
    if previous is not None:
        configure_policy_reader(previous)


@pytest.fixture
def operation_clock() -> Iterator[FixedClock]:
    with use_clock(FixedClock(NOW)) as clock:
        yield clock  # type: ignore[misc]


@pytest.fixture
def client_customer(db: object) -> Any:
    Customer = apps.get_model("customers", "Customer")
    return Customer.objects.create(external_reference="glina-cus-000123")


@pytest.fixture
def glina_customer(db: object) -> Any:
    Customer = apps.get_model("customers", "Customer")
    return Customer.objects.get(customer_type="GLINA")


@pytest.fixture
def policy(db: object) -> Any:
    Policy = apps.get_model("policies", "Policy")
    return Policy.objects.create(
        management_policy_id=uuid.uuid4(),
        product_code="202612000001",
        name="Apólice A",
        currency="USD",
        synced_at=timezone.now(),
    )


@pytest.fixture
def policy_balance(policy: Any) -> PolicyBalance:
    return PolicyBalance.objects.create(
        policy=policy,
        issued_quantity=Decimal("1000"),
        glina_quantity=Decimal("1000"),
        reserved_quantity=Decimal("0"),
        available_quantity=Decimal("1000"),
    )


@pytest.fixture
def client_position(
    client_customer: Any, policy: Any, policy_balance: PolicyBalance
) -> PositionBalance:
    policy_balance.glina_quantity = Decimal("800")
    policy_balance.available_quantity = Decimal("800")
    policy_balance.save(update_fields=["glina_quantity", "available_quantity", "updated_at"])
    return PositionBalance.objects.create(
        customer=client_customer,
        policy=policy,
        quantity=Decimal("200"),
        reserved_quantity=Decimal("0"),
        available_quantity=Decimal("200"),
    )


@pytest.fixture
def price_reader() -> StaticPriceReader:
    return StaticPriceReader(Decimal("10"))
