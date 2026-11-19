from typing import Any, cast
from uuid import UUID

from django import forms
from django.contrib import messages
from django.db.models import QuerySet
from django.http import HttpRequest, HttpResponse
from django.template.response import TemplateResponse

from apps.core.admin import BaseAdmin, admin
from apps.core.errors import ApiError
from apps.geo import services
from apps.geo.models import Commune, Quartier, Region


@admin.register(Region)
class RegionAdmin(BaseAdmin):
    list_display = ("name", "code")
    search_fields = ("name",)


@admin.register(Commune)
class CommuneAdmin(BaseAdmin):
    list_display = ("name", "region")
    list_filter = ("region",)
    search_fields = ("name",)


def _actor(request: HttpRequest) -> UUID:
    return cast(UUID, request.user.pk)


class FreezeForm(forms.Form):
    reason = forms.CharField(
        label="Motif du gel (affiché sur la page du quartier)",
        widget=forms.Textarea(attrs={"rows": 3}),
        max_length=500,
    )


@admin.register(Quartier)
class QuartierAdmin(BaseAdmin):
    list_display = ("name", "commune", "state", "is_frozen", "is_active", "population_estimate")
    list_filter = ("state", "is_frozen", "is_active", "commune")
    search_fields = ("name", "slug")
    prepopulated_fields = {"slug": ("name",)}
    autocomplete_fields = ("commune", "cover")
    # L'état et le gel ne changent que par les actions ci-dessous : règles et journal d'audit.
    readonly_fields = (
        "state",
        "is_frozen",
        "frozen_reason",
        "frozen_at",
        "created_at",
        "updated_at",
    )
    actions = ("open_quartiers", "freeze_quartiers", "unfreeze_quartiers")

    @admin.action(description="Ouvrir (au moins 1 animateur et 2 trésoriers)")
    def open_quartiers(self, request: HttpRequest, queryset: QuerySet[Quartier]) -> None:
        for quartier in queryset:
            try:
                services.open_quartier(quartier, _actor(request))
            except ApiError as error:
                self.message_user(request, f"{quartier} : {error.message}", messages.ERROR)
            else:
                self.message_user(request, f"{quartier} est ouvert.", messages.SUCCESS)

    @admin.action(description="Geler le coffre (motif obligatoire)")
    def freeze_quartiers(
        self, request: HttpRequest, queryset: QuerySet[Quartier]
    ) -> HttpResponse | None:
        form = FreezeForm(request.POST if "apply" in request.POST else None)
        if "apply" in request.POST and form.is_valid():
            for quartier in queryset:
                services.set_frozen(quartier, _actor(request), True, form.cleaned_data["reason"])
            self.message_user(request, f"{queryset.count()} quartier(s) gelé(s).", messages.SUCCESS)
            return None
        context: dict[str, Any] = {
            **self.admin_site.each_context(request),
            "title": "Geler le coffre",
            "form": form,
            "quartiers": queryset,
            "action": "freeze_quartiers",
            "opts": self.model._meta,
        }
        return TemplateResponse(request, "admin/geo/quartier/freeze.html", context)

    @admin.action(description="Dégeler le coffre")
    def unfreeze_quartiers(self, request: HttpRequest, queryset: QuerySet[Quartier]) -> None:
        for quartier in queryset:
            services.set_frozen(quartier, _actor(request), False)
        self.message_user(request, f"{queryset.count()} quartier(s) dégelé(s).", messages.SUCCESS)
