"""Router HTTP do módulo policies. Cada slice pendura a própria rota nele com @router."""

from ninja import Router

router = Router(tags=["policies"])
