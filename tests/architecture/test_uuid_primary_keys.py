"""Toda tabela do projeto tem chave primária UUID; id sequencial nunca (ADR 0010).

Vale para os models de `maud.*`, inclusive o usuário (`shared.User`). Ficam de fora as tabelas
internas do Django (grupo, permissão, log do admin) e as de ligação que ele cria sozinho
(grupos e permissões do usuário).
"""

from django.apps import apps
from django.db import models


def test_every_project_model_uses_uuid_primary_key() -> None:
    sequential = [
        f"{model._meta.label}.{model._meta.pk.name} ({type(model._meta.pk).__name__})"
        for model in apps.get_models()
        if model.__module__.startswith("maud.")
        and not model._meta.auto_created
        and not isinstance(model._meta.pk, models.UUIDField)
    ]
    assert not sequential, f"Chave primária tem de ser UUID: {sequential}"


def test_user_model_uses_uuid_primary_key() -> None:
    from django.contrib.auth import get_user_model

    assert isinstance(get_user_model()._meta.pk, models.UUIDField)
