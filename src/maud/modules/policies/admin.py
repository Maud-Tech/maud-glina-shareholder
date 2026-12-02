from django.contrib import admin
from django.http import HttpRequest

from maud.modules.policies.models import Policy


class ReadOnlyAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
    """Somente leitura: escrita só pelas slices do módulo."""

    def has_add_permission(self, request: HttpRequest) -> bool:
        return False

    def has_change_permission(self, request: HttpRequest, obj: object | None = None) -> bool:
        return False

    def has_delete_permission(self, request: HttpRequest, obj: object | None = None) -> bool:
        return False


@admin.register(Policy)
class PolicyAdmin(ReadOnlyAdmin):
    list_display = ("management_policy_id", "total_pieces", "synced_at", "created_at")
    search_fields = ("management_policy_id",)
