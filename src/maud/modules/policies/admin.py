from django.contrib import admin
from django.http import HttpRequest

from maud.modules.policies.models import Policy


@admin.register(Policy)
class PolicyAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
    """Somente leitura: escrita só pelas slices do módulo."""

    list_display = ("management_policy_id", "created_at")
    search_fields = ("management_policy_id",)

    def has_add_permission(self, request: HttpRequest) -> bool:
        return False

    def has_change_permission(self, request: HttpRequest, obj: Policy | None = None) -> bool:
        return False

    def has_delete_permission(self, request: HttpRequest, obj: Policy | None = None) -> bool:
        return False
