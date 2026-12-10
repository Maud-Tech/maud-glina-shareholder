from decimal import Decimal
from typing import NoReturn

import pytest

from maud.modules.operations.models import PolicyBalance
from maud.shared.testing import ApiClient

pytestmark = pytest.mark.django_db


def test_policy_balance_is_returned_for_product_code(
    api: ApiClient, policy_balance: PolicyBalance
) -> None:
    policy_balance.glina_quantity = Decimal("700")
    policy_balance.reserved_quantity = Decimal("100")
    policy_balance.available_quantity = Decimal("600")
    policy_balance.save(
        update_fields=[
            "glina_quantity",
            "reserved_quantity",
            "available_quantity",
            "updated_at",
        ]
    )

    response = api.get("/products/202612000001/balance")

    assert response.status_code == 200
    assert response.json() == {
        "product_code": "202612000001",
        "issued_quantity": "1000.00000000",
        "glina_quantity": "700.00000000",
        "reserved_quantity": "100.00000000",
        "available_quantity": "600.00000000",
    }


def test_unknown_product_is_rejected_with_404(
    api: ApiClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    def missing_policy(product_code: str) -> NoReturn:
        from maud.shared.errors import NotFoundError

        raise NotFoundError("Apólice não encontrada.", code="policy_not_found")

    monkeypatch.setattr(
        "maud.modules.operations.features.get_product_balance.handler.get_policy_by_product_code",
        missing_policy,
    )

    response = api.get("/products/202612999999/balance")

    assert response.status_code == 404
    assert response.json()["code"] == "policy_not_found"


def test_policy_without_balance_returns_zero_quantities(api: ApiClient, policy: object) -> None:
    response = api.get("/products/202612000001/balance")

    assert response.status_code == 200
    assert response.json() == {
        "product_code": "202612000001",
        "issued_quantity": "0.00000000",
        "glina_quantity": "0.00000000",
        "reserved_quantity": "0.00000000",
        "available_quantity": "0.00000000",
    }
    assert PolicyBalance.objects.count() == 0
