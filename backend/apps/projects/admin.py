from django.http import HttpRequest

from apps.core.admin import BaseAdmin, ReadOnlyAdmin, ReadOnlyInline, admin
from apps.projects.models import AllocationRequest, BudgetItem, Project


class BudgetItemInline(ReadOnlyInline):
    model = BudgetItem
    fields = ("position", "label", "quantity", "unit_price")
    ordering = ("position",)


@admin.register(Project)
class ProjectAdmin(BaseAdmin):
    """Le budget, l'objectif, le statut et l'argent suivent les règles de l'application (A8.5) :
    le back-office les consulte sans pouvoir les changer. Texte et dates restent corrigeables."""

    list_display = ("title", "quartier", "category", "goal_amount", "status", "created_at")
    list_filter = ("status", "category", "quartier")
    search_fields = ("title", "slug", "quartier__name")
    readonly_fields = (
        "quartier", "slug", "goal_amount", "status", "created_by", "cover", "cancelled_reason",
        "cancel_requested_by", "cancel_requested_at", "closing_key", "completed_at",
    )  # fmt: skip
    inlines = (BudgetItemInline,)

    def has_add_permission(self, request: HttpRequest) -> bool:
        return False


@admin.register(AllocationRequest)
class AllocationRequestAdmin(ReadOnlyAdmin):
    list_display = ("project", "amount", "status", "requested_by", "created_at", "decided_at")
    list_filter = ("status",)
    exclude = ("decision_key",)
