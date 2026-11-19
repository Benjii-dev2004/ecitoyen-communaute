from apps.core.admin import BaseAdmin, ReadOnlyAdmin, admin
from apps.reports.models import Report, ReportConfirmation


@admin.register(Report)
class ReportAdmin(BaseAdmin):
    list_display = ("category", "quartier", "status", "confirmations_count", "created_at")
    list_filter = ("status", "category", "quartier")
    search_fields = ("description", "quartier__name")
    date_hierarchy = "created_at"
    autocomplete_fields = ("quartier", "author", "duplicate_of", "resolved_by_event", "resolved_by")
    readonly_fields = ("confirmations_count", "created_at", "updated_at")


@admin.register(ReportConfirmation)
class ReportConfirmationAdmin(ReadOnlyAdmin):
    list_display = ("report", "user", "created_at")
