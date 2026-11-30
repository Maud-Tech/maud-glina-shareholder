"""Router HTTP do módulo customers. Cada slice pendura a própria rota nele com @router."""

from ninja import Router

router = Router(tags=["customers"])
