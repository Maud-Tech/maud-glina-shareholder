"""Router HTTP do módulo holders. Cada slice pendura a própria rota nele com @router."""

from ninja import Router

router = Router(tags=["holders"])
