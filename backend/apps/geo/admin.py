from apps.core.admin import BaseAdmin, admin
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


@admin.register(Quartier)
class QuartierAdmin(BaseAdmin):
    list_display = ("name", "commune", "state", "is_frozen", "is_active", "population_estimate")
    list_filter = ("state", "is_frozen", "is_active", "commune")
    search_fields = ("name", "slug")
    prepopulated_fields = {"slug": ("name",)}
    autocomplete_fields = ("commune", "cover")
    readonly_fields = ("created_at", "updated_at")
