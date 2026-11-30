"""Clientes que vêm da Glina. Só este módulo escreve nestas tabelas.

Da Glina a Maud guarda só o id do cliente lá (`external_reference`). Nenhum dado pessoal.
"""

import uuid

from django.db import models
from django.db.models import Q


class Customer(models.Model):
    """Cliente da Glina. Nasce quando alguém se cadastra lá (`POST /api/v1/customers`)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    # O id que a Glina usa para esse cliente. Sempre existe e não se repete.
    external_reference = models.CharField(max_length=255, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "cliente"
        verbose_name_plural = "clientes"
        constraints = [
            models.CheckConstraint(
                condition=~Q(external_reference=""), name="ck_customer_external_reference_required"
            ),
        ]

    def __str__(self) -> str:
        return self.external_reference
