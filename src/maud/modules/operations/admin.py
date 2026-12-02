from django.contrib import admin
from django.http import HttpRequest

from maud.modules.operations.models import Operation, Position


class ReadOnlyAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
    """Somente leitura: escrita só pelas slices do módulo."""

    def has_add_permission(self, request: HttpRequest) -> bool:
        return False

    def has_change_permission(self, request: HttpRequest, obj: object | None = None) -> bool:
        return False

    def has_delete_permission(self, request: HttpRequest, obj: object | None = None) -> bool:
        return False


@admin.register(Operation)
class OperationAdmin(ReadOnlyAdmin):
    list_display = (
        "id",
        "operation_type",
        "customer",
        "policy",
        "quantity",
        "unit_price",
        "price_date",
        "total_amount",
        "currency",
        "status",
        "trade_date",
        "settlement_date",
    )
    list_filter = ("operation_type", "status", "trade_date")
    search_fields = ("id", "customer__external_reference", "policy__management_policy_id")


@admin.register(Position)
class PositionAdmin(ReadOnlyAdmin):
    list_display = (
        "position_date",
        "customer",
        "policy",
        "opening_operation",
        "open_date",
        "open_price",
        "quantity",
        "current_price",
        "price_reference_date",
    )
    list_filter = ("position_date",)
    search_fields = ("customer__external_reference", "policy__management_policy_id")
