from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Any

import pytest

from maud.modules.operations.features.list_operations.handler import ListOperationsQuery, execute
from maud.modules.operations.models import Operation, OperationPricing
from maud.shared.testing import ApiClient

pytestmark = pytest.mark.django_db
type Customer = Any
type Policy = Any


def create_operation(
    customer: Customer,
    policy: Policy,
    *,
    trade_date: date,
    status: str = "RESERVED",
) -> Operation:
    return Operation.objects.create(
        operation_type=2,
        customer=customer,
        policy=policy,
        total_amount=Decimal("1000.00"),
        currency="USD",
        status=status,
        reserved_until=datetime(2026, 12, 14, 12, tzinfo=UTC),
        trade_date=trade_date,
        settlement_date=date(2026, 12, 5) if status == "SETTLED" else None,
        paid_amount=Decimal("1000.00") if status == "SETTLED" else None,
        paid_currency="USD" if status == "SETTLED" else "",
        paid_at=datetime(2026, 12, 5, 12, tzinfo=UTC) if status == "SETTLED" else None,
        payment_reference="payment-1" if status == "SETTLED" else None,
        cancellation_reason="",
    )


def add_pricing(
    operation: Operation,
    version: int,
    price: str,
    quantity: str,
    *,
    reason: str = "",
) -> OperationPricing:
    return OperationPricing.objects.create(
        operation=operation,
        version=version,
        unit_price=Decimal(price),
        price_reference_date=date(2026, 12, 3),
        quantity=Decimal(quantity),
        rounding_residual=Decimal("0.000000000000"),
        price_status="FINAL",
        is_default=False,
        reason=reason,
    )


def test_date_range_is_required(api: ApiClient) -> None:
    response = api.get("/operations")

    assert response.status_code == 422


def test_operations_are_filtered_by_inclusive_trade_date_range(
    client_customer: Customer, policy: Policy
) -> None:
    first = create_operation(client_customer, policy, trade_date=date(2026, 12, 1))
    last = create_operation(client_customer, policy, trade_date=date(2026, 12, 31))
    create_operation(client_customer, policy, trade_date=date(2027, 1, 1))

    result = execute(ListOperationsQuery(date(2026, 12, 1), date(2026, 12, 31)))

    assert {item.operation_id for item in result} == {first.id, last.id}


def test_reversed_date_range_is_rejected_with_400(api: ApiClient) -> None:
    response = api.get("/operations", {"start_date": "2026-12-31", "end_date": "2026-12-01"})

    assert response.status_code == 400
    assert response.json()["code"] == "invalid_date_range"


def test_date_range_above_366_days_is_rejected_with_400(api: ApiClient) -> None:
    start = date(2026, 1, 1)
    response = api.get(
        "/operations",
        {"start_date": start.isoformat(), "end_date": (start + timedelta(days=366)).isoformat()},
    )

    assert response.status_code == 400
    assert response.json()["code"] == "date_range_too_large"


def test_operations_can_be_filtered_by_customer(
    client_customer: Customer, glina_customer: Customer, policy: Policy
) -> None:
    wanted = create_operation(client_customer, policy, trade_date=date(2026, 12, 4))
    create_operation(glina_customer, policy, trade_date=date(2026, 12, 4))

    result = execute(
        ListOperationsQuery(
            date(2026, 12, 1),
            date(2026, 12, 31),
            customer_external_reference="glina-cus-000123",
        )
    )

    assert [item.operation_id for item in result] == [wanted.id]


def test_operations_can_be_filtered_by_product_code(
    client_customer: Customer, policy: Policy
) -> None:
    wanted = create_operation(client_customer, policy, trade_date=date(2026, 12, 4))
    other_policy = type(policy).objects.create(
        management_policy_id="274b1d78-1bb5-4ef0-9847-7c0b8e41b143",
        product_code="202612000002",
        name="Apólice B",
        currency="USD",
        synced_at=datetime(2026, 12, 4, 12, tzinfo=UTC),
    )
    create_operation(client_customer, other_policy, trade_date=date(2026, 12, 4))

    result = execute(
        ListOperationsQuery(date(2026, 12, 1), date(2026, 12, 31), product_code="202612000001")
    )

    assert [item.operation_id for item in result] == [wanted.id]


def test_operations_can_be_filtered_by_status(client_customer: Customer, policy: Policy) -> None:
    wanted = create_operation(
        client_customer, policy, trade_date=date(2026, 12, 4), status="SETTLED"
    )
    create_operation(client_customer, policy, trade_date=date(2026, 12, 4))

    result = execute(ListOperationsQuery(date(2026, 12, 1), date(2026, 12, 31), status="SETTLED"))

    assert [item.operation_id for item in result] == [wanted.id]


def test_operation_list_returns_complete_operation_details(
    client_customer: Customer, policy: Policy
) -> None:
    operation = create_operation(
        client_customer, policy, trade_date=date(2026, 12, 4), status="SETTLED"
    )
    add_pricing(operation, 1, "10", "100")

    item = execute(ListOperationsQuery(date(2026, 12, 4), date(2026, 12, 4)))[0]

    assert item.model_dump(mode="json", exclude={"pricing_versions"}) == {
        "operation_id": str(operation.id),
        "operation_type": 2,
        "customer_id": str(client_customer.id),
        "customer_type": "CLIENT",
        "customer_external_reference": "glina-cus-000123",
        "policy_id": str(policy.management_policy_id),
        "product_code": "202612000001",
        "policy_name": "Apólice A",
        "status": "SETTLED",
        "total_amount": "1000.00",
        "currency": "USD",
        "reserved_until": "2026-12-14T12:00:00Z",
        "trade_date": "2026-12-04",
        "settlement_date": "2026-12-05",
        "paid_amount": "1000.00",
        "paid_currency": "USD",
        "paid_at": "2026-12-05T12:00:00Z",
        "payment_reference": "payment-1",
        "cancellation_reason": "",
        "created_at": item.created_at.isoformat().replace("+00:00", "Z"),
        "updated_at": item.updated_at.isoformat().replace("+00:00", "Z"),
    }


def test_operations_return_management_policy_id(client_customer: Customer, policy: Policy) -> None:
    create_operation(client_customer, policy, trade_date=date(2026, 12, 4))

    item = execute(ListOperationsQuery(date(2026, 12, 4), date(2026, 12, 4)))[0]

    assert item.policy_id == policy.management_policy_id
    assert item.policy_id != policy.id


def test_operation_list_returns_all_pricing_versions(
    client_customer: Customer, policy: Policy
) -> None:
    operation = create_operation(client_customer, policy, trade_date=date(2026, 12, 4))
    add_pricing(operation, 2, "8", "125", reason="Preço corrigido")
    add_pricing(operation, 1, "10", "100")

    item = execute(ListOperationsQuery(date(2026, 12, 4), date(2026, 12, 4)))[0]

    assert [pricing.version for pricing in item.pricing_versions] == [1, 2]
    assert item.pricing_versions[0].unit_price == "10.000000000000"
    assert item.pricing_versions[1].quantity == "125.00000000"
    assert item.pricing_versions[1].reason == "Preço corrigido"


def test_empty_result_returns_empty_list(db: object) -> None:
    result = execute(ListOperationsQuery(date(2026, 12, 1), date(2026, 12, 31)))

    assert result == []
