"""Router HTTP do módulo operations. Cada slice pendura a própria rota nele com @router."""

from ninja import Router

router = Router(tags=["operations"])

# Posição do cliente (`/api/v1/positions`): mora aqui porque movimentos e saldos são deste módulo.
positions_router = Router(tags=["positions"])
