"""A consulta HTTP devolve operações completas e exige o período."""

import pytest

from maud.shared.testing import ApiClient

pytestmark = pytest.mark.django_db


def test_operation_read_requires_date_range(api: ApiClient) -> None:
    assert api.get("/operations").status_code == 422


def test_operation_read_without_matches_returns_empty_list(api: ApiClient) -> None:
    response = api.get("/operations", {"start_date": "2026-12-01", "end_date": "2026-12-31"})

    assert response.status_code == 200
    assert response.json() == []
