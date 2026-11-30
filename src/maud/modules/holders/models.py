"""Titulares e a relação deles com as apólices. Só este módulo escreve nestas tabelas.

As regras de domain/holder.py se repetem aqui como constraints, para o banco recusar o que a
slice deixasse passar por engano.
"""

import uuid

from django.db import models
from django.db.models import F, Q

from maud.modules.holders.domain.holder import HolderPolicyStatus, HolderType

OPEN_STATUSES = [HolderPolicyStatus.ACTIVE.value, HolderPolicyStatus.SUSPENDED.value]


class Holder(models.Model):
    """Titular: Glina, cliente ou conta técnica. Nasce quando alguém se cadastra na Glina."""

    class Type(models.TextChoices):
        GLINA = HolderType.GLINA.value, "Glina"
        CLIENT = HolderType.CLIENT.value, "Cliente"
        TECHNICAL_ACCOUNT = HolderType.TECHNICAL_ACCOUNT.value, "Conta técnica"

    # Identificador opaco e imutável: gerado aqui, nunca editado, sem significado de negócio.
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    holder_type = models.CharField(max_length=20, choices=Type.choices)
    # O id que a Glina usa para esse titular. Sempre existe e não se repete.
    external_reference = models.CharField(max_length=255, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "titular"
        verbose_name_plural = "titulares"
        constraints = [
            models.CheckConstraint(
                condition=Q(holder_type__in=[choice.value for choice in HolderType]),
                name="ck_holder_type_valid",
            ),
            models.CheckConstraint(
                condition=~Q(external_reference=""), name="ck_holder_external_reference_required"
            ),
        ]

    def __str__(self) -> str:
        return f"{self.get_holder_type_display()} {self.external_reference}"


class HolderPolicy(models.Model):
    """Relação de um titular com uma apólice: início, término (vazio enquanto vale) e status."""

    class Status(models.TextChoices):
        ACTIVE = HolderPolicyStatus.ACTIVE.value, "Ativo"
        SUSPENDED = HolderPolicyStatus.SUSPENDED.value, "Suspenso"
        ENDED = HolderPolicyStatus.ENDED.value, "Encerrado"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    holder = models.ForeignKey(Holder, on_delete=models.PROTECT, related_name="policy_links")
    policy = models.ForeignKey(
        "policies.Policy", on_delete=models.PROTECT, related_name="holder_links"
    )
    start_date = models.DateField()
    end_date = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.ACTIVE)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "relação titular × apólice"
        verbose_name_plural = "relações titular × apólice"
        constraints = [
            models.CheckConstraint(
                condition=Q(end_date__isnull=True) | Q(end_date__gte=F("start_date")),
                name="ck_holder_policy_end_not_before_start",
            ),
            # Encerrada sempre com término; ativa e suspensa nunca com término.
            models.CheckConstraint(
                condition=Q(status=HolderPolicyStatus.ENDED.value, end_date__isnull=False)
                | Q(status__in=OPEN_STATUSES, end_date__isnull=True),
                name="ck_holder_policy_status_matches_end_date",
            ),
            # Uma relação não encerrada por titular e apólice. Encerrada, pode abrir outra.
            models.UniqueConstraint(
                fields=["holder", "policy"],
                condition=Q(status__in=OPEN_STATUSES),
                name="uq_holder_policy_one_open",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.holder} × {self.policy} ({self.get_status_display()})"
