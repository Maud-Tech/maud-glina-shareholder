from datetime import date, timedelta
from decimal import Decimal
from typing import Any

import pytest

from maud.modules.operations.conftest import StaticPriceReader as FixedPriceReader
from maud.modules.operations.domain.operation import (
    CustomerType,
    OperationType,
)
from maud.modules.operations.features.create_operation.handler import (
    CreateOperationCommand,
    execute,
)
from maud.modules.operations.models import (
    Operation,
    OperationPricing,
    PolicyBalance,
    PositionBalance,
)
from maud.modules.operations.ports import PolicyPriceStatus, PriceQuote, PriceReadError
from maud.shared.clock import FixedClock
from maud.shared.errors import DomainError, NotFoundError

pytestmark = pytest.mark.django_db
type Customer = Any
type Policy = Any


def command(
    *,
    operation_type: OperationType = OperationType.BUY,
    customer_type: CustomerType = CustomerType.CLIENT,
    customer_external_reference: str | None = "glina-cus-000123",
    product_code: str = "202612000001",
    amount: Decimal = Decimal("1000"),
    currency: str = "USD",
    key: str = "operation-1",
) -> CreateOperationCommand:
    return CreateOperationCommand(
        customer_type,
        customer_external_reference,
        product_code,
        operation_type,
        amount,
        currency,
        key,
    )


def test_operation_with_unknown_customer_is_rejected_with_404(
    policy: Policy, price_reader: FixedPriceReader, operation_clock: FixedClock
) -> None:
    with pytest.raises(NotFoundError, match="Cliente") as error:
        execute(command(customer_external_reference="missing"), price_reader)
    assert error.value.code == "customer_not_found"


def test_operation_with_unknown_product_code_is_rejected_with_404(
    client_customer: Customer, price_reader: FixedPriceReader, operation_clock: FixedClock
) -> None:
    with pytest.raises(NotFoundError, match="Apólice") as error:
        execute(command(product_code="202612999999"), price_reader)
    assert error.value.code == "policy_not_found"


def test_client_operation_without_external_reference_is_rejected_with_422(
    policy: Policy, price_reader: FixedPriceReader, operation_clock: FixedClock
) -> None:
    with pytest.raises(DomainError) as error:
        execute(command(customer_external_reference=None), price_reader)
    assert error.value.code == "customer_reference_required"


def test_glina_operation_with_external_reference_is_rejected_with_422(
    policy: Policy, price_reader: FixedPriceReader, operation_clock: FixedClock
) -> None:
    with pytest.raises(DomainError) as error:
        execute(
            command(
                operation_type=OperationType.CONTRIBUTION,
                customer_type=CustomerType.GLINA,
                customer_external_reference="GLINA",
            ),
            price_reader,
        )
    assert error.value.code == "glina_reference_not_allowed"


def test_client_buy_with_available_inventory_reserves_policy_quantity(
    client_customer: Customer,
    policy_balance: PolicyBalance,
    price_reader: FixedPriceReader,
    operation_clock: FixedClock,
) -> None:
    result = execute(command(), price_reader)
    policy_balance.refresh_from_db()
    assert result.quantity == Decimal("100.00000000")
    assert policy_balance.glina_quantity == Decimal("1000")
    assert policy_balance.reserved_quantity == Decimal("100")
    assert policy_balance.available_quantity == Decimal("900")
    assert result.reserved_until == operation_clock.now() + timedelta(days=10)


def test_operation_quantity_is_truncated_to_eight_decimal_places(
    client_customer: Customer,
    policy_balance: PolicyBalance,
    operation_clock: FixedClock,
) -> None:
    result = execute(command(amount=Decimal("100.009")), FixedPriceReader(Decimal("3")))
    assert result.quantity == Decimal("33.33333333")
    pricing = OperationPricing.objects.get(operation_id=result.operation_id)
    assert pricing.rounding_residual == Decimal("0.000000010000")
    assert Operation.objects.get(pk=result.operation_id).total_amount == Decimal("100.00")


def test_buy_above_available_inventory_is_rejected_with_422(
    client_customer: Customer,
    policy_balance: PolicyBalance,
    price_reader: FixedPriceReader,
    operation_clock: FixedClock,
) -> None:
    with pytest.raises(DomainError) as error:
        execute(command(amount=Decimal("10001")), price_reader)
    assert error.value.code == "insufficient_policy_balance"


def test_client_sell_with_available_position_reserves_customer_quantity(
    client_position: PositionBalance,
    policy_balance: PolicyBalance,
    price_reader: FixedPriceReader,
    operation_clock: FixedClock,
) -> None:
    execute(command(operation_type=OperationType.SELL), price_reader)
    client_position.refresh_from_db()
    assert client_position.quantity == Decimal("200")
    assert client_position.reserved_quantity == Decimal("100")
    assert client_position.available_quantity == Decimal("100")


def test_sell_above_available_position_is_rejected_with_422(
    client_position: PositionBalance,
    policy_balance: PolicyBalance,
    price_reader: FixedPriceReader,
    operation_clock: FixedClock,
) -> None:
    with pytest.raises(DomainError) as error:
        execute(command(operation_type=OperationType.SELL, amount=Decimal("2001")), price_reader)
    assert error.value.code == "insufficient_position_balance"


def test_glina_buy_is_rejected_with_422(
    glina_customer: Customer,
    policy_balance: PolicyBalance,
    price_reader: FixedPriceReader,
    operation_clock: FixedClock,
) -> None:
    with pytest.raises(DomainError) as error:
        execute(
            command(customer_type=CustomerType.GLINA, customer_external_reference=None),
            price_reader,
        )
    assert error.value.code == "trading_requires_client"


def test_client_contribution_is_rejected_with_422(
    client_customer: Customer,
    policy: Policy,
    price_reader: FixedPriceReader,
    operation_clock: FixedClock,
) -> None:
    with pytest.raises(DomainError) as error:
        execute(command(operation_type=OperationType.CONTRIBUTION), price_reader)
    assert error.value.code == "contribution_requires_glina"


def test_glina_contribution_is_created_reserved_without_changing_balance(
    glina_customer: Customer,
    policy_balance: PolicyBalance,
    price_reader: FixedPriceReader,
    operation_clock: FixedClock,
) -> None:
    execute(
        command(
            operation_type=OperationType.CONTRIBUTION,
            customer_type=CustomerType.GLINA,
            customer_external_reference=None,
        ),
        price_reader,
    )
    policy_balance.refresh_from_db()
    assert policy_balance.issued_quantity == Decimal("1000")
    assert policy_balance.glina_quantity == Decimal("1000")


def test_repeated_operation_request_with_same_key_returns_same_operation(
    client_customer: Customer,
    policy_balance: PolicyBalance,
    price_reader: FixedPriceReader,
    operation_clock: FixedClock,
) -> None:
    first = execute(command(), price_reader)
    second = execute(command(), price_reader)
    policy_balance.refresh_from_db()
    assert second.operation_id == first.operation_id
    assert Operation.objects.count() == 1
    assert policy_balance.reserved_quantity == Decimal("100")


def test_operation_pricing_records_preliminary_default_price(
    client_customer: Customer,
    policy_balance: PolicyBalance,
    operation_clock: FixedClock,
) -> None:
    result = execute(
        command(key="preliminary-price"),
        FixedPriceReader(Decimal("10"), PolicyPriceStatus.PRELIMINARY, True),
    )

    pricing = OperationPricing.objects.get(operation_id=result.operation_id)
    assert (result.price_status, result.is_default_price) == ("PRELIMINARY", True)
    assert (pricing.price_status, pricing.is_default) == ("PRELIMINARY", True)


def test_management_price_failure_is_rejected_as_price_unavailable(
    client_customer: Customer,
    policy_balance: PolicyBalance,
    operation_clock: FixedClock,
) -> None:
    class FailingPriceReader:
        def get_price(self, *, product_code: str, currency: str, on: date) -> PriceQuote:
            raise PriceReadError("offline")

    with pytest.raises(DomainError) as error:
        execute(command(key="price-offline"), FailingPriceReader())

    assert error.value.code == "price_unavailable"
