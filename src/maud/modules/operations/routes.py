"""Ponto de entrada HTTP do módulo operations (usado só por config/api.py).

Importar o endpoint de uma slice registra a rota dela no router do módulo.
Slice nova com rota HTTP = uma linha de import aqui.
"""

from maud.modules.operations.features.change_operation_status import endpoint as _status  # noqa: F401
from maud.modules.operations.features.create_operation import endpoint as _create  # noqa: F401
from maud.modules.operations.features.get_product_balance import endpoint as _balance  # noqa: F401
from maud.modules.operations.features.get_product_open_items import (  # noqa: F401
    endpoint as _open_items,
)
from maud.modules.operations.features.list_customer_positions import (  # noqa: F401
    endpoint as _positions,
)
from maud.modules.operations.features.list_operations import endpoint as _list  # noqa: F401
from maud.modules.operations.router import positions_router, product_balances_router, router

__all__ = ["positions_router", "product_balances_router", "router"]
