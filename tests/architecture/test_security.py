"""Toda rota é protegida (ADR 0010): a API exige chave e o Swagger exige login de staff.

Rota pública só a da lista PUBLIC_PATHS, cada uma com o motivo.
"""

import re

import pytest
from django.contrib.auth import get_user_model
from django.test import Client
from django.urls import URLPattern, URLResolver, get_resolver

from maud.config.api import api

PUBLIC_PATHS = {
    "health": "verificação de saúde do compose/servidor; não devolve dado nenhum",
}
PROTECTED_PREFIXES = ("api/v1/", "admin/")
DOCS_URLS = ("/api/v1/docs", "/api/v1/openapi.json")


def top_level_paths() -> list[str]:
    paths = []
    for pattern in get_resolver().url_patterns:
        if isinstance(pattern, URLPattern | URLResolver):
            paths.append(str(pattern.pattern))
    return paths


def test_every_api_operation_requires_authentication() -> None:
    schema = api.get_openapi_schema()
    unprotected = [
        f"{method.upper()} {path}"
        for path, operations in schema["paths"].items()
        for method, operation in operations.items()
        if not operation.get("security")
    ]
    assert not unprotected, f"Rotas sem autenticação: {unprotected}"


def test_only_known_paths_are_public() -> None:
    unknown = [
        path
        for path in top_level_paths()
        if path not in PUBLIC_PATHS and not path.startswith(PROTECTED_PREFIXES)
    ]
    assert not unknown, f"Rota fora da API e do admin precisa de motivo em PUBLIC_PATHS: {unknown}"


@pytest.mark.django_db
@pytest.mark.parametrize("url", DOCS_URLS)
def test_swagger_without_login_redirects_to_admin_login(url: str) -> None:
    response = Client().get(url)

    assert response.status_code == 302
    assert "/admin/login/" in response["Location"]


@pytest.mark.django_db
@pytest.mark.parametrize("url", DOCS_URLS)
def test_swagger_opens_for_staff(url: str) -> None:
    client = Client()
    client.force_login(get_user_model().objects.create_user("staff", is_staff=True))

    assert client.get(url).status_code == 200


def test_every_api_operation_without_key_returns_401() -> None:
    client = Client()
    schema = api.get_openapi_schema()
    accepted = []
    for path, operations in schema["paths"].items():
        url = re.sub(r"\{[^}]+\}", "00000000-0000-0000-0000-000000000000", path)
        for method in operations:
            status = getattr(client, method)(url).status_code
            if status != 401:
                accepted.append(f"{method.upper()} {path} -> {status}")
    assert not accepted, f"Responderam sem chave: {accepted}"
