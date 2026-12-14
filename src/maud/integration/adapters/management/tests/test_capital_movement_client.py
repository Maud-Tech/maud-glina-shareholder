import json
from typing import Any

import pytest

from maud.integration.adapters.management.client import ManagementCapitalMovementClient


class Response:
    status = 201

    def read(self) -> bytes:
        return json.dumps(
            {
                "operation_id": "ad844ab0-524e-4536-b753-e95c7a12f16e",
                "status": "BOOKED",
                "ticket_id": "ticket-1",
            }
        ).encode()

    def __enter__(self) -> "Response":
        return self

    def __exit__(self, *args: object) -> None:
        return None


def test_capital_movement_request_uses_payload_key_and_credentials(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: dict[str, Any] = {}

    def open_request(request: Any, timeout: int) -> Response:
        captured.update(
            url=request.full_url,
            payload=json.loads(request.data),
            api_key=request.headers["X-api-key"],
            idempotency_key=request.headers["Idempotency-key"],
            timeout=timeout,
        )
        return Response()

    monkeypatch.setattr("urllib.request.urlopen", open_request)
    payload = {"operation_id": "ad844ab0-524e-4536-b753-e95c7a12f16e"}

    ManagementCapitalMovementClient("http://management:8000/", "secret", 7).send(
        payload, idempotency_key=payload["operation_id"]
    )

    assert captured == {
        "url": "http://management:8000/api/v1/capital-movements/settled",
        "payload": payload,
        "api_key": "secret",
        "idempotency_key": payload["operation_id"],
        "timeout": 7,
    }
