from apps.core.admin import ReadOnlyAdmin, ReadOnlyInline, admin
from apps.expenses.models import Expense, ExpenseApproval


class ExpenseApprovalInline(ReadOnlyInline):
    model = ExpenseApproval
    fields = ("approver", "decision", "comment", "created_at")
    show_change_link = False


@admin.register(Expense)
class ExpenseAdmin(ReadOnlyAdmin):
    list_display = ("purpose", "quartier", "amount", "payout_method", "status", "created_at")
    list_filter = ("status", "payout_method", "quartier")
    search_fields = ("purpose", "supplier_name", "quartier__name")
    date_hierarchy = "created_at"
    exclude = ("supplier_phone",)
    inlines = (ExpenseApprovalInline,)


@admin.register(ExpenseApproval)
class ExpenseApprovalAdmin(ReadOnlyAdmin):
    list_display = ("expense", "approver", "decision", "created_at")
    list_filter = ("decision",)
