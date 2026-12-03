"""Cadastrar o cliente identificado pela referência externa da Glina.

Passo a passo:
    1. executa uma única vez por Idempotency-Key
    2. valida e normaliza a referência externa
    3. cria o cliente com UUID interno, ou devolve o cliente já existente

Idempotente: a mesma chave e referência devolvem a mesma resposta.
Evento:      nenhum; o Gateway recebe a resposta síncrona e este fato não é publicado para fora.
Erros:       422 external_reference_required, external_reference_too_long
             409 idempotency_key_reused; referência existente volta como recusa no endpoint
"""

from dataclasses import dataclass

from maud.modules.customers.domain.customer import CustomerType, validate_external_reference
from maud.modules.customers.features.register_customer.schemas import RegisterCustomerResult
from maud.modules.customers.models import Customer
from maud.shared.idempotency import run_idempotent


@dataclass(frozen=True)
class RegisterCustomerCommand:
    external_reference: str
    idempotency_key: str


def execute(command: RegisterCustomerCommand) -> RegisterCustomerResult:
    """Roda o cadastro uma única vez por Idempotency-Key."""
    return run_idempotent(
        scope="customers.register_customer",
        key=command.idempotency_key,
        request={"external_reference": command.external_reference},
        response_model=RegisterCustomerResult,
        operation=lambda: register_customer(command),
    )


def register_customer(command: RegisterCustomerCommand) -> RegisterCustomerResult:
    # 1. Valida e normaliza.
    reference = validate_external_reference(command.external_reference)

    # 2. `get_or_create` também serializa duas tentativas simultâneas pela constraint única.
    customer, created = Customer.objects.get_or_create(
        external_reference=reference,
        defaults={"customer_type": CustomerType.CLIENT.value},
    )
    return RegisterCustomerResult(
        customer_id=customer.id,
        external_reference=customer.external_reference or reference,
        created=created,
    )
