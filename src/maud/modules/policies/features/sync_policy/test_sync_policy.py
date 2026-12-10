from uuid import uuid4

import pytest

from maud.modules.policies.features.sync_policy.handler import execute
from maud.modules.policies.ports import PolicySource
from maud.shared.errors import NotFoundError

pytestmark = pytest.mark.django_db


class FakePolicyReader:
    def __init__(self, source: PolicySource | None) -> None:
        self.source = source
        self.calls: list[str] = []

    def get_by_product_code(self, product_code: str) -> PolicySource | None:
        self.calls.append(product_code)
        return self.source


def test_missing_local_policy_is_created_from_management() -> None:
    source = PolicySource(uuid4(), "202612000001", "Glina USD Global", "USD")
    reader = FakePolicyReader(source)

    policy = execute(source.product_code, reader)

    assert policy.management_policy_id == source.management_policy_id
    assert (policy.product_code, policy.name, policy.currency) == (
        "202612000001",
        "Glina USD Global",
        "USD",
    )
    assert reader.calls == ["202612000001"]


def test_unknown_product_code_is_not_found() -> None:
    with pytest.raises(NotFoundError) as error:
        execute("202612999999", FakePolicyReader(None))

    assert error.value.code == "policy_not_found"
