"""Identidade local das apólices sincronizadas do app de gestão."""

import uuid

from django.db import models
from django.db.models import Q


class Policy(models.Model):
    """Apólice identificada pelo mesmo código de produto nos dois sistemas."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    management_policy_id = models.UUIDField(unique=True, editable=False)
    product_code = models.CharField(max_length=12, unique=True)
    name = models.CharField(max_length=200)
    currency = models.CharField(max_length=3)
    synced_at = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "apólice"
        verbose_name_plural = "apólices"
        constraints = [
            models.CheckConstraint(
                condition=Q(product_code__regex=r"^[0-9]{12}$"),
                name="ck_policy_product_code_format",
            ),
            models.CheckConstraint(
                condition=Q(currency__regex=r"^[A-Z]{3}$"), name="ck_policy_currency_format"
            ),
        ]

    def __str__(self) -> str:
        return f"{self.name} - {self.product_code}"
