from django.contrib import admin
from django.http import HttpRequest

from maud.modules.customers.models import Customer


@admin.register(Customer)
class CustomerAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
    """Somente leitura: escrita só pelas slices do módulo."""

    list_display = ("external_reference", "customer_type", "id", "created_at", "updated_at")
    list_filter = ("customer_type",)
    search_fields = ("external_reference", "id")

    def has_add_permission(self, request: HttpRequest) -> bool:
        return False

    def has_change_permission(self, request: HttpRequest, obj: Customer | None = None) -> bool:
        return False

    def has_delete_permission(self, request: HttpRequest, obj: Customer | None = None) -> bool:
        return False
