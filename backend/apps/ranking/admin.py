from apps.core.admin import BaseAdmin, ReadOnlyAdmin, admin
from apps.ranking.models import Badge, PointEvent, QuartierBadge, QuartierScore, Season, UserBadge


@admin.register(Season)
class SeasonAdmin(BaseAdmin):
    list_display = ("name", "starts_at", "ends_at", "status", "closed_at")
    list_filter = ("status",)


@admin.register(QuartierScore)
class QuartierScoreAdmin(ReadOnlyAdmin):
    list_display = ("quartier", "season", "eligible", "total", "rank_national", "rank_commune")
    list_filter = ("season", "eligible", "is_final")
    search_fields = ("quartier__name",)
    ordering = ("season", "rank_national")


@admin.register(PointEvent)
class PointEventAdmin(ReadOnlyAdmin):
    list_display = ("user", "points", "reason", "created_at")
    list_filter = ("reason",)
    search_fields = ("user__full_name",)


@admin.register(Badge)
class BadgeAdmin(BaseAdmin):
    list_display = ("name", "code", "for_quartier", "rule")
    search_fields = ("name", "code")


@admin.register(UserBadge)
class UserBadgeAdmin(ReadOnlyAdmin):
    list_display = ("user", "badge", "awarded_at")


@admin.register(QuartierBadge)
class QuartierBadgeAdmin(ReadOnlyAdmin):
    list_display = ("quartier", "badge", "season", "awarded_at")
