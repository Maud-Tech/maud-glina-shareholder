from uuid import UUID, uuid4

import pytest
from django.utils import timezone

from maud.modules.policies.features.get_policy_accepting_operations.handler import execute
from maud.modules.policies.models import Policy
from maud.modules.policies.ports import PolicyReadError, PolicySource
from maud.shared.errors import DomainError, NotFoundError

pytestmark = pytest.mark.django_db

CODE = "202612000001"


class FakePolicyReader:
    def __init__(self, source: PolicySource | None, *, unavailable: bool = False) -> None:
        self.source = source
        self.unavailable = unavailable
        self.calls: list[str] = []

    def get_by_product_code(self, product_code: str) -> PolicySource | None:
        self.calls.append(product_code)
        if self.unavailable:
            raise PolicyReadError("Management indisponível")
        return self.source


def source(**changes: object) -> PolicySource:
    data: dict[str, object] = {
        "management_policy_id": uuid4(),
        "product_code": CODE,
        "name": "Glina USD Global",
        "currency": "USD",
        "accepts_operations": True,
        "operation_blockers": (),
    }
    data.update(changes)
    return PolicySource(**data)  # type: ignore[arg-type]


def local_copy(management_policy_id: UUID, name: str = "Nome antigo") -> Policy:
    return Policy.objects.create(
        management_policy_id=management_policy_id,
        product_code=CODE,
        name=name,
        currency="USD",
        synced_at=timezone.now(),
    )


def test_policy_accepting_operations_is_returned_and_name_refreshed() -> None:
    """Produto aceita: segue, e o nome da cópia local passa a ser o da gestão."""
    management = source()
    local_copy(management.management_policy_id)

    policy = execute(CODE, FakePolicyReader(management))

    assert policy.name == "Glina USD Global"
    assert Policy.objects.get(product_code=CODE).name == "Glina USD Global"


def test_first_use_creates_the_local_policy() -> None:
    management = source()

    policy = execute(CODE, FakePolicyReader(management))

    assert policy.management_policy_id == management.management_policy_id


def test_policy_not_accepting_operations_is_rejected_with_422() -> None:
    """Produto inativo, encerrado, apólice vencida...: recusa com os motivos da gestão."""
    management = source(
        accepts_operations=False, operation_blockers=("product_not_active", "policy_expired")
    )

    with pytest.raises(DomainError) as error:
        execute(CODE, FakePolicyReader(management))

    assert error.value.code == "policy_not_accepting_operations"
    assert "product_not_active" in error.value.message
    assert "policy_expired" in error.value.message
    assert not Policy.objects.exists()


def test_missing_accepts_flag_is_treated_as_not_accepting() -> None:
    """A gestão não disse se aceita: nunca libera por falta de informação."""
    with pytest.raises(DomainError) as error:
        execute(CODE, FakePolicyReader(source(accepts_operations=None)))

    assert error.value.code == "policy_not_accepting_operations"


def test_management_unavailable_is_rejected_with_422() -> None:
    with pytest.raises(DomainError) as error:
        execute(CODE, FakePolicyReader(None, unavailable=True))

    assert error.value.code == "policy_status_unavailable"


def test_unknown_product_code_is_rejected_with_404() -> None:
    with pytest.raises(NotFoundError) as error:
        execute(CODE, FakePolicyReader(None))

    assert error.value.code == "policy_not_found"


def test_policy_identity_change_is_rejected_with_422() -> None:
    """A gestão devolveu outra apólice para o mesmo código: não opera em cima de divergência."""
    local_copy(uuid4())

    with pytest.raises(DomainError) as error:
        execute(CODE, FakePolicyReader(source()))

    assert error.value.code == "policy_out_of_sync"


def test_every_call_asks_management_again() -> None:
    """Sem cache: duas operações seguidas, duas perguntas à gestão."""
    management = source()
    reader = FakePolicyReader(management)

    execute(CODE, reader)
    execute(CODE, reader)

    assert reader.calls == [CODE, CODE]
