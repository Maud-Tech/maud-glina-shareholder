"""Toda tabela do projeto tem chave primária UUID; id sequencial nunca (ADR 0010).

Vale para os models de `maud.*`. As tabelas internas do Django (usuário, grupo, permissão,
log do admin) seguem as do próprio Django.
"""

from django.apps import apps
from django.db import models


def test_every_project_model_uses_uuid_primary_key() -> None:
    sequential = [
        f"{model._meta.label}.{model._meta.pk.name} ({type(model._meta.pk).__name__})"
        for model in apps.get_models()
        if model.__module__.startswith("maud.") and not isinstance(model._meta.pk, models.UUIDField)
    ]
    assert not sequential, f"Chave primária tem de ser UUID: {sequential}"
