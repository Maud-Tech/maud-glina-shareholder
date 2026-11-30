from django.contrib import admin
from django.http import HttpRequest

from maud.modules.holders.models import Holder, HolderPolicy


class ReadOnlyAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
    """Somente leitura: escrita só pelas slices do módulo."""

    def has_add_permission(self, request: HttpRequest) -> bool:
        return False

    def has_change_permission(self, request: HttpRequest, obj: object | None = None) -> bool:
        return False

    def has_delete_permission(self, request: HttpRequest, obj: object | None = None) -> bool:
        return False


@admin.register(Holder)
class HolderAdmin(ReadOnlyAdmin):
    list_display = ("external_reference", "holder_type", "id", "created_at")
    list_filter = ("holder_type",)
    search_fields = ("external_reference", "id")


@admin.register(HolderPolicy)
class HolderPolicyAdmin(ReadOnlyAdmin):
    list_display = ("holder", "policy", "status", "start_date", "end_date")
    list_filter = ("status",)
    search_fields = ("holder__external_reference",)
