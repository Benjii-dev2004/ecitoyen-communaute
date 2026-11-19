"""Le registre se consulte et se filtre ici, mais ne se modifie jamais (B5)."""

from apps.core.admin import ReadOnlyAdmin, ReadOnlyInline, admin
from apps.ledger.models import LedgerAccount, LedgerLine, LedgerTransaction


@admin.register(LedgerAccount)
class LedgerAccountAdmin(ReadOnlyAdmin):
    list_display = ("name", "type", "quartier", "project", "current_balance", "created_at")
    list_filter = ("type",)
    search_fields = ("name", "quartier__name", "project__title")
    list_select_related = ("balance", "quartier", "project")

    @admin.display(description="solde (FCFA)")
    def current_balance(self, account: LedgerAccount) -> int:
        return account.balance.balance


class LedgerLineInline(ReadOnlyInline):
    model = LedgerLine
    fields = ("account", "amount")
    show_change_link = False


@admin.register(LedgerTransaction)
class LedgerTransactionAdmin(ReadOnlyAdmin):
    list_display = ("seq", "type", "description", "created_at")
    list_filter = ("type",)
    search_fields = ("description", "hash")
    ordering = ("-seq",)
    inlines = (LedgerLineInline,)
