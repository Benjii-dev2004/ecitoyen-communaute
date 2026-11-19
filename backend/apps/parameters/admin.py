from __future__ import annotations

from django.forms import ModelForm
from django.http import HttpRequest

from apps.core.admin import BaseAdmin, admin
from apps.parameters.models import Setting


@admin.register(Setting)
class SettingAdmin(BaseAdmin):
    list_display = ("key", "value", "updated_at", "updated_by")
    search_fields = ("key", "description")
    readonly_fields = ("updated_by", "updated_at")

    def save_model(
        self, request: HttpRequest, obj: Setting, form: ModelForm[Setting], change: bool
    ) -> None:
        obj.updated_by_id = request.user.pk
        super().save_model(request, obj, form, change)
