from django.contrib import admin
from django.http import HttpRequest

from maud.modules.operations.models import (
    Operation,
    OperationPricing,
    PolicyBalance,
    PolicyMovement,
    PositionBalance,
    PositionMovement,
)


class ReadOnlyAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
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
        "total_amount",
        "currency",
        "status",
        "trade_date",
    )
    list_filter = ("operation_type", "status", "trade_date")
    search_fields = ("id", "customer__external_reference", "policy__product_code")


@admin.register(OperationPricing)
class OperationPricingAdmin(ReadOnlyAdmin):
    list_display = (
        "operation",
        "version",
        "unit_price",
        "quantity",
        "price_reference_date",
        "price_status",
        "is_default",
    )
    list_filter = ("price_status", "is_default")


@admin.register(PolicyBalance)
class PolicyBalanceAdmin(ReadOnlyAdmin):
    list_display = (
        "policy",
        "issued_quantity",
        "glina_quantity",
        "reserved_quantity",
        "available_quantity",
        "version",
    )


@admin.register(PositionBalance)
class PositionBalanceAdmin(ReadOnlyAdmin):
    list_display = (
        "customer",
        "policy",
        "quantity",
        "reserved_quantity",
        "available_quantity",
        "version",
    )


@admin.register(PolicyMovement, PositionMovement)
class MovementAdmin(ReadOnlyAdmin):
    list_display = ("operation", "phase", "revision", "effective_at", "recorded_at")
