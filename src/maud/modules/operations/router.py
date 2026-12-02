"""Router HTTP do módulo operations. Cada slice pendura a própria rota nele com @router."""

from ninja import Router

router = Router(tags=["operations"])
