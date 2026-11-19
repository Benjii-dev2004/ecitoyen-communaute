"""Bases du back-office (A11.4, thème Unfold, en français).

`ReadOnlyAdmin` sert à tout ce qui touche l'argent, les votes, la sécurité ou les valeurs
calculées : consultable et filtrable, jamais modifiable ici. Les changements passent par les
services et, plus tard, par des actions dédiées avec motif et confirmation (étape 13).
"""

from typing import Any

from django.contrib import admin
from django.db.models import Model
from django.http import HttpRequest
from unfold.admin import ModelAdmin, TabularInline


class BaseAdmin(ModelAdmin):  # type: ignore[misc]
    list_per_page = 50
    show_full_result_count = False


class ReadOnlyAdmin(BaseAdmin):
    def has_add_permission(self, request: HttpRequest, obj: Model | None = None) -> bool:
        return False

    def has_change_permission(self, request: HttpRequest, obj: Model | None = None) -> bool:
        return False

    def has_delete_permission(self, request: HttpRequest, obj: Model | None = None) -> bool:
        return False


class ReadOnlyInline(TabularInline):  # type: ignore[misc]
    extra = 0
    can_delete = False
    show_change_link = True

    def has_add_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        return False

    def has_change_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        return False

    def get_readonly_fields(self, request: HttpRequest, obj: Any = None) -> list[str]:
        return list(self.fields or [field.name for field in self.model._meta.fields])


class EditableInline(TabularInline):  # type: ignore[misc]
    extra = 0


__all__ = ["BaseAdmin", "EditableInline", "ReadOnlyAdmin", "ReadOnlyInline", "admin"]
