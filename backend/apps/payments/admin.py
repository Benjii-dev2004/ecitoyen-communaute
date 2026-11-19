from apps.core.admin import ReadOnlyAdmin, admin
from apps.payments.models import Donation, Payout, ReconciliationReport, WebhookEvent


@admin.register(Donation)
class DonationAdmin(ReadOnlyAdmin):
    list_display = ("short_ref", "quartier", "project", "amount", "method", "status", "created_at")
    list_filter = ("status", "method", "quartier")
    search_fields = ("short_ref", "provider_ref", "donor_name")
    date_hierarchy = "created_at"
    # Le téléphone du donateur sert au reçu ; il n'est pas affiché ici.
    exclude = ("donor_phone",)


@admin.register(Payout)
class PayoutAdmin(ReadOnlyAdmin):
    list_display = ("expense", "amount", "method", "status", "attempts", "created_at")
    list_filter = ("status", "method")
    exclude = ("phone",)


@admin.register(WebhookEvent)
class WebhookEventAdmin(ReadOnlyAdmin):
    list_display = ("provider", "external_id", "signature_ok", "processed_at", "created_at")
    list_filter = ("provider", "signature_ok")
    search_fields = ("external_id",)


@admin.register(ReconciliationReport)
class ReconciliationReportAdmin(ReadOnlyAdmin):
    list_display = ("date", "provider", "ledger_total", "provider_total", "difference", "status")
    list_filter = ("status", "provider")
