"""Apólices do lado do passivo e o preço delas. Só este módulo escreve nestas tabelas.

O cadastro da apólice (número, seguradora, vigência) é do app de gestão. Aqui fica uma linha por
apólice, com o identificador dela na gestão, a quantidade e o preço que a gestão divulga. Nada é
lido do banco da gestão: o worker do passivo lê a API de leitura dela e grava aqui.
"""

import uuid

from django.db import models
from django.db.models import Q

# Quantidade com 8 casas (como `Shares`); preço com 12 casas, como chega da gestão.
QUANTITY_DIGITS, QUANTITY_PLACES = 28, 8
PRICE_DIGITS, PRICE_PLACES = 30, 12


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


class PolicyPrice(models.Model):
    """Preço do pedaço da apólice numa data, como a gestão divulgou. Nunca editado.

    Ainda sem `@append_only`: com a marca, o teste transacional não consegue limpar a tabela
    (TRUNCATE recusado). Ver docs/journal.md de 2026-12-02.

    O preço divulgado pela gestão é o preço usado. Correção chega como versão nova da mesma data.
    A boleta usa o último preço gravado aqui.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    policy = models.ForeignKey(Policy, on_delete=models.PROTECT, related_name="prices")
    # Data a que o preço se refere (data-base).
    price_date = models.DateField()
    unit_price = models.DecimalField(max_digits=PRICE_DIGITS, decimal_places=PRICE_PLACES)
    # Versão da gestão para essa data.
    version = models.PositiveIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "preço da apólice"
        verbose_name_plural = "preços da apólice"
        constraints = [
            models.UniqueConstraint(
                fields=["policy", "price_date", "version"], name="uq_policy_price_date_version"
            ),
            models.CheckConstraint(
                condition=Q(unit_price__gt=0), name="ck_policy_price_unit_price_positive"
            ),
            models.CheckConstraint(condition=Q(version__gte=1), name="ck_policy_price_version"),
        ]

    def __str__(self) -> str:
        return f"{self.policy} {self.price_date} v{self.version}: {self.unit_price}"
