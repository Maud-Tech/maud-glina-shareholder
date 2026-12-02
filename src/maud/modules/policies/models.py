"""Apólices do lado do passivo. Só este módulo escreve nestas tabelas.

O cadastro da apólice (número, seguradora, vigência) e o preço dela são do app de gestão. Aqui fica
uma linha por apólice, com o identificador dela na gestão e a quantidade. Nada é lido do banco da
gestão: o worker do passivo lê a API de leitura dela e grava aqui. O preço não é guardado aqui:
boleta e posição pegam o preço na gestão e gravam o valor e a data usados.
"""

import uuid

from django.db import models
from django.db.models import Q

# Quantidade com 8 casas (como `Shares`).
QUANTITY_DIGITS, QUANTITY_PLACES = 28, 8


class Policy(models.Model):
    """Apólice no passivo, ligada à apólice do app de gestão pelo identificador de lá."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    management_policy_id = models.UUIDField(unique=True, editable=False)
    # Quantidade total da apólice, como a gestão manda. A soma das cautelas do dia tem de bater.
    total_pieces = models.DecimalField(max_digits=QUANTITY_DIGITS, decimal_places=QUANTITY_PLACES)
    # Última vez que o worker leu esta apólice na gestão.
    synced_at = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "apólice"
        verbose_name_plural = "apólices"
        constraints = [
            models.CheckConstraint(
                condition=Q(total_pieces__gt=0), name="ck_policy_total_pieces_positive"
            ),
        ]

    def __str__(self) -> str:
        return str(self.management_policy_id)
