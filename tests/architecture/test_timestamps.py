"""Toda tabela do projeto registra quando a linha nasceu e quando mudou pela última vez (ADR 0010).

Vale para os models de `maud.*`, inclusive o usuário. Ficam de fora as tabelas de ligação que o
Django cria sozinho.
"""

from django.apps import apps
from django.db import models


def test_every_project_model_has_created_at_and_updated_at() -> None:
    missing = []
    for model in apps.get_models():
        if not model.__module__.startswith("maud.") or model._meta.auto_created:
            continue
        fields = {field.name: field for field in model._meta.get_fields()}
        created = fields.get("created_at")
        updated = fields.get("updated_at")
        if not (isinstance(created, models.DateTimeField) and created.auto_now_add):
            missing.append(f"{model._meta.label}.created_at (auto_now_add)")
        if not (isinstance(updated, models.DateTimeField) and updated.auto_now):
            missing.append(f"{model._meta.label}.updated_at (auto_now)")
    assert not missing, f"Faltam campos de data: {missing}"
