"""Apólices do lado do passivo. Só este módulo escreve nestas tabelas.

O cadastro da apólice (número, seguradora, vigência) é do app de gestão. Aqui fica uma linha por
apólice, com o identificador dela na gestão, para o passivo apontar para ela (titulares, e depois
pedaços e reservas). Nada é lido do banco da gestão: o identificador vem pela API de leitura.
"""

import uuid

from django.db import models


class Policy(models.Model):
    """Apólice no passivo, ligada à apólice do app de gestão pelo identificador de lá."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    management_policy_id = models.UUIDField(unique=True, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "apólice"
        verbose_name_plural = "apólices"

    def __str__(self) -> str:
        return str(self.management_policy_id)
