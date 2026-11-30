"""Ponto de entrada HTTP do módulo holders (usado só por config/api.py).

Importar o endpoint de uma slice registra a rota dela no router do módulo.
Slice nova com rota HTTP = uma linha de import aqui.
"""

from maud.modules.holders.router import router

__all__ = ["router"]
