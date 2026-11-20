from typing import Any

from django import forms
from django.contrib import messages
from django.db.models import QuerySet
from django.http import HttpRequest, HttpResponse
from django.template.response import TemplateResponse

from apps.core.admin import ReadOnlyAdmin, admin
from apps.core.errors import ApiError
from apps.payments import services
from apps.payments.models import Donation, Payout, ReconciliationReport, WebhookEvent


class RefundForm(forms.Form):
    reason = forms.CharField(
        label="Motif du remboursement (public, inscrit au registre)",
        widget=forms.Textarea(attrs={"rows": 3}),
        max_length=500,
    )


@admin.register(Donation)
class DonationAdmin(ReadOnlyAdmin):
    list_display = ("short_ref", "quartier", "project", "amount", "method", "status", "created_at")
    list_filter = ("status", "method", "quartier")
    search_fields = ("short_ref", "provider_ref", "donor_name")
    date_hierarchy = "created_at"
    # Le téléphone du donateur sert au reçu ; il n'est pas affiché ici.
    exclude = ("donor_phone",)
    actions = ("refund_donations",)

    @admin.action(description="Rembourser (motif obligatoire, réservé aux administrateurs)")
    def refund_donations(
        self, request: HttpRequest, queryset: QuerySet[Donation]
    ) -> HttpResponse | None:
        """DON-10, RG-DON-10 — écriture inverse publique ; SMS au donateur."""
        if not request.user.is_superuser:
            self.message_user(
                request, "Seul un administrateur peut rembourser un don.", messages.ERROR
            )
            return None
        form = RefundForm(request.POST if "apply" in request.POST else None)
        if "apply" in request.POST and form.is_valid():
            for donation in queryset:
                try:
                    services.refund(donation.pk, request.user.pk, form.cleaned_data["reason"])
                except ApiError as error:
                    self.message_user(request, f"{donation} : {error.message}", messages.ERROR)
                else:
                    self.message_user(request, f"{donation} remboursé.", messages.SUCCESS)
            return None
        context: dict[str, Any] = {
            **self.admin_site.each_context(request),
            "title": "Rembourser",
            "form": form,
            "donations": queryset,
            "action": "refund_donations",
            "opts": self.model._meta,
        }
        return TemplateResponse(request, "admin/payments/donation/refund.html", context)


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
