"""Sincronizar sob demanda a identidade local de uma apólice pelo código do produto."""

from django.db import transaction

from maud.modules.policies.models import Policy
from maud.modules.policies.ports import PolicyReader, PolicyReadError, get_policy_reader
from maud.shared.clock import get_clock
from maud.shared.errors import NotFoundError


@transaction.atomic
def execute(product_code: str, reader: PolicyReader | None = None) -> Policy:
    try:
        source = (reader or get_policy_reader()).get_by_product_code(product_code)
    except PolicyReadError as error:
        raise NotFoundError("Apólice não encontrada.", code="policy_not_found") from error
    if source is None:
        raise NotFoundError("Apólice não encontrada.", code="policy_not_found")

    policy, _ = Policy.objects.update_or_create(
        product_code=source.product_code,
        defaults={
            "management_policy_id": source.management_policy_id,
            "name": source.name,
            "currency": source.currency,
            "synced_at": get_clock().now(),
        },
    )
    return policy
