"""Monta a API pública: um router por módulo, autenticação e tradução de erros de domínio."""

from django.conf import settings
from django.contrib.admin.views.decorators import staff_member_required
from django.http import HttpRequest, HttpResponse
from ninja import NinjaAPI
from ninja.operation import Operation

from maud.integration.api import build_policy_reader, build_price_reader
from maud.integration.jobs import dispatch_management_capital_movement_now
from maud.modules.customers import routes as customers_routes
from maud.modules.example import routes as example_routes
from maud.modules.operations import routes as operations_routes
from maud.modules.operations.ports import configure_price_reader
from maud.modules.policies.api import configure_policy_reader
from maud.shared.errors import ConflictError, DomainError, NotFoundError
from maud.shared.http import ApiKey
from maud.shared.outbox import configure_immediate_dispatcher


class MaudApi(NinjaAPI):
    def get_openapi_operation_id(self, operation: Operation) -> str:
        """`<módulo>_<função>`, ex.: `example_post_item`.

        O padrão do Ninja usa o caminho Python inteiro, e aí mover uma pasta mudaria o contrato
        (clientes gerados por parceiros quebrariam). Este id só muda se mudar o módulo ou a função.
        """
        parts = operation.view_func.__module__.split(".")
        module = parts[parts.index("modules") + 1] if "modules" in parts else parts[1]
        return f"{module}_{operation.view_func.__name__}"


api = MaudApi(
    title="Maud · Glina · Passivo",
    version="1",
    description=(
        "App de passivo da arquitetura Glina: sabe de quem é cada pedaço. "
        "É com ele que a Glina fala, passando pelo porteiro."
    ),
    urls_namespace="api-v1",
    # Toda rota exige chave (ADR 0010). Rota sem autenticação não existe: o teste de arquitetura
    # tests/architecture/test_security.py recusa.
    auth=ApiKey(),
    # Swagger em /api/v1/docs e o schema em /api/v1/openapi.json: só com login de staff do admin.
    docs_decorator=staff_member_required,
)

api.add_router("/example", example_routes.router)
api.add_router("/customers", customers_routes.router)
configure_price_reader(
    build_price_reader(
        settings.MANAGEMENT_API_URL,
        settings.MANAGEMENT_API_KEY,
        settings.MANAGEMENT_API_TIMEOUT_SECONDS,
    )
)
configure_policy_reader(
    build_policy_reader(
        settings.MANAGEMENT_API_URL,
        settings.MANAGEMENT_API_KEY,
        settings.MANAGEMENT_API_TIMEOUT_SECONDS,
    )
)
configure_immediate_dispatcher(dispatch_management_capital_movement_now)
api.add_router("/operations", operations_routes.router)
api.add_router("/positions", operations_routes.positions_router)
api.add_router("/products", operations_routes.product_balances_router)


def _error(request: HttpRequest, exc: DomainError, status: int) -> HttpResponse:
    return api.create_response(request, {"code": exc.code, "message": exc.message}, status=status)


@api.exception_handler(NotFoundError)
def _not_found(request: HttpRequest, exc: NotFoundError) -> HttpResponse:
    return _error(request, exc, 404)


@api.exception_handler(ConflictError)
def _conflict(request: HttpRequest, exc: ConflictError) -> HttpResponse:
    return _error(request, exc, 409)


@api.exception_handler(DomainError)
def _domain(request: HttpRequest, exc: DomainError) -> HttpResponse:
    return _error(request, exc, 422)
