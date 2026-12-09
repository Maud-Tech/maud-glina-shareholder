"""Ponto de entrada HTTP do módulo customers (usado só por config/api.py).

Importar o endpoint de uma slice registra a rota dela no router do módulo.
Slice nova com rota HTTP = uma linha de import aqui.
"""

from maud.modules.customers.features.list_customers import endpoint as _list  # noqa: F401
from maud.modules.customers.features.register_customer import endpoint as _register  # noqa: F401
from maud.modules.customers.router import router

__all__ = ["router"]
