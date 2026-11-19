from apps.core.admin import BaseAdmin, EditableInline, ReadOnlyAdmin, admin
from apps.projects.models import AllocationRequest, BudgetItem, Project


class BudgetItemInline(EditableInline):
    model = BudgetItem
    fields = ("label", "quantity", "unit_price")


@admin.register(Project)
class ProjectAdmin(BaseAdmin):
    list_display = ("title", "quartier", "category", "goal_amount", "status", "created_at")
    list_filter = ("status", "category", "quartier")
    search_fields = ("title", "slug", "quartier__name")
    prepopulated_fields = {"slug": ("title",)}
    autocomplete_fields = ("quartier", "created_by", "cover")
    inlines = (BudgetItemInline,)


@admin.register(AllocationRequest)
class AllocationRequestAdmin(ReadOnlyAdmin):
    list_display = ("project", "amount", "status", "requested_by", "created_at", "decided_at")
    list_filter = ("status",)
