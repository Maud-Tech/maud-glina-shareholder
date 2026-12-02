"""Clientes. Só este módulo escreve nestas tabelas.

Da Glina a Maud guarda só o id do cliente lá (`external_reference`). Nenhum dado pessoal.
A própria Glina também é uma linha desta tabela (`customer_type = GLINA`): ela é a dona das
apólices, e a compra de um cliente é uma venda da Glina mais uma compra do cliente.
"""

import uuid

from django.db import models
from django.db.models import Q

from maud.modules.customers.domain.customer import CustomerType


class Customer(models.Model):
    """Cliente da Glina (nasce no `POST /api/v1/customers`) ou a própria Glina."""

    class Type(models.TextChoices):
        CLIENT = CustomerType.CLIENT.value, "Cliente"
        GLINA = CustomerType.GLINA.value, "Glina"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    # Identifica a Glina: GLINA na linha dela, CLIENT nos clientes.
    customer_type = models.CharField(max_length=10, choices=Type.choices, default=Type.CLIENT)
    # O id que a Glina usa para esse cliente: sempre existe no cliente e não se repete.
    # Vazio só na linha da própria Glina, que não tem id lá.
    external_reference = models.CharField(max_length=255, unique=True, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "cliente"
        verbose_name_plural = "clientes"
        constraints = [
            # Cliente sempre com referência; a Glina sempre sem.
            models.CheckConstraint(
                condition=Q(
                    customer_type=CustomerType.CLIENT.value, external_reference__isnull=False
                )
                & ~Q(external_reference="")
                | Q(customer_type=CustomerType.GLINA.value, external_reference__isnull=True),
                name="ck_customer_reference_matches_type",
            ),
            models.CheckConstraint(
                condition=Q(customer_type__in=[item.value for item in CustomerType]),
                name="ck_customer_type_valid",
            ),
            # Uma Glina só.
            models.UniqueConstraint(
                fields=["customer_type"],
                condition=Q(customer_type=CustomerType.GLINA.value),
                name="uq_customer_single_glina",
            ),
        ]

    def __str__(self) -> str:
        if self.customer_type == CustomerType.GLINA.value:
            return "Glina"
        return self.external_reference or str(self.id)
