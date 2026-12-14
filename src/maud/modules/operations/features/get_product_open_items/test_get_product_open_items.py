from decimal import Decimal
from typing import Any

import pytest

from maud.modules.operations.conftest import StaticPriceReader
from maud.modules.operations.domain.operation import CustomerType, OperationType
from maud.modules.operations.features.create_operation.handler import (
    CreateOperationCommand,
)
from maud.modules.operations.features.create_operation.handler import (
    execute as create_operation,
)
from maud.modules.operations.models import PolicyBalance, PositionBalance
from maud.shared.clock import FixedClock
from maud.shared.testing import ApiClient

pytestmark = pytest.mark.django_db
CODE = "202612000001"


def empty_inventory(balance: PolicyBalance) -> None:
    balance.issued_quantity = balance.glina_quantity = balance.available_quantity = Decimal(0)
    balance.save(
        update_fields=["issued_quantity", "glina_quantity", "available_quantity", "updated_at"]
    )


def test_product_without_anything_open_returns_all_zero(
    api: ApiClient, policy_balance: PolicyBalance
) -> None:
    empty_inventory(policy_balance)

    response = api.get(f"/products/{CODE}/open-items")

    assert response.status_code == 200
    assert response.json() == {
        "product_code": CODE,
        "has_open_items": False,
        "pending_operations": {"count": 0, "operation_ids": []},
        "customer_positions": {
            "customers": 0,
            "quantity": "0.00000000",
            "reserved_quantity": "0.00000000",
        },
        "glina_inventory": {"quantity": "0.00000000"},
    }


def test_glina_inventory_alone_counts_as_open(
    api: ApiClient, policy_balance: PolicyBalance
) -> None:
    """Pedaços da própria Glina, sem cliente, também impedem suspender."""
    body = api.get(f"/products/{CODE}/open-items").json()

    assert body["has_open_items"] is True
    assert body["glina_inventory"] == {"quantity": "1000.00000000"}


def test_customer_positions_are_counted_and_summed(
    api: ApiClient, client_position: PositionBalance, policy_balance: PolicyBalance
) -> None:
    empty_inventory(policy_balance)

    body = api.get(f"/products/{CODE}/open-items").json()

    assert body["has_open_items"] is True
    assert body["customer_positions"] == {
        "customers": 1,
        "quantity": "200.00000000",
        "reserved_quantity": "0.00000000",
    }


def test_customer_position_back_to_zero_does_not_count(
    api: ApiClient, client_position: PositionBalance, policy_balance: PolicyBalance
) -> None:
    empty_inventory(policy_balance)
    client_position.quantity = client_position.available_quantity = Decimal(0)
    client_position.save(update_fields=["quantity", "available_quantity", "updated_at"])

    body = api.get(f"/products/{CODE}/open-items").json()

    assert body["has_open_items"] is False
    assert body["customer_positions"]["customers"] == 0


def test_operations_awaiting_settlement_are_listed_with_everything_else(
    api: ApiClient,
    client_customer: Any,
    policy_balance: PolicyBalance,
    operation_clock: FixedClock,
) -> None:
    """Operação aguardando liquidação aparece junto com o resto: a resposta traz tudo."""
    created = create_operation(
        CreateOperationCommand(
            CustomerType.CLIENT,
            client_customer.external_reference,
            CODE,
            OperationType.BUY,
            Decimal("1000"),
            "USD",
            "buy-1",
        ),
        StaticPriceReader(Decimal("10")),
    )

    body = api.get(f"/products/{CODE}/open-items").json()

    assert body["pending_operations"] == {
        "count": 1,
        "operation_ids": [str(created.operation_id)],
    }
    assert body["glina_inventory"] == {"quantity": "1000.00000000"}
    assert body["has_open_items"] is True


def test_product_never_seen_returns_all_zero_without_asking_management(
    api: ApiClient, management_accepts_operations: None
) -> None:
    from maud.modules.policies.api import configure_policy_reader

    class ManagementThatMustNotBeAsked:
        def get_by_product_code(self, product_code: str) -> None:
            raise AssertionError("open-items não pode consultar a gestão")

    configure_policy_reader(ManagementThatMustNotBeAsked())

    body = api.get("/products/202612999999/open-items").json()

    assert body["has_open_items"] is False
    assert body["product_code"] == "202612999999"


def test_invalid_product_code_is_rejected_with_422(api: ApiClient) -> None:
    response = api.get("/products/abc/open-items")

    assert response.status_code == 422
    assert response.json()["code"] == "product_code_invalid"
