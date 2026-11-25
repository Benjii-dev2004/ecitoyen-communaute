from typing import Any

from django import forms
from django.contrib import messages
from django.db.models import QuerySet
from django.http import HttpRequest, HttpResponse
from django.template.response import TemplateResponse
from django.utils.html import format_html

from apps.core.admin import BaseAdmin, ReadOnlyAdmin, admin
from apps.core.errors import ApiError
from apps.reports import services
from apps.reports.models import Report, ReportConfirmation
from apps.uploads.storage import public_url
from apps.users.models import User


class RejectForm(forms.Form):
    """RG-SIG-02 et RG-SIG-06 — seul le rejet pour abus compte pour le blocage de l'auteur."""

    kind = forms.ChoiceField(label="Type de rejet", choices=Report.RejectionKind.choices)
    reason = forms.CharField(label="Motif", min_length=5, widget=forms.Textarea)


class DuplicateForm(forms.Form):
    original = forms.UUIDField(
        label="Identifiant du signalement d'origine",
        help_text="Copié depuis la fiche du signalement déjà connu.",
    )


@admin.register(Report)
class ReportAdmin(BaseAdmin):
    """Le cycle de vie suit les règles de l'application (A8.7) : le back-office consulte et
    modère par des actions dédiées (rejet, doublon)."""

    list_display = (
        "category", "quartier", "status", "confirmations_count", "photo_flagged",
        "rejection_kind", "created_at",
    )  # fmt: skip
    list_filter = ("status", "category", "photo_flagged", "rejection_kind", "quartier")
    search_fields = ("description", "quartier__name")
    date_hierarchy = "created_at"
    exclude = ("client_key",)
    readonly_fields = (
        "photo_preview", "quartier", "author", "category", "description", "location", "status",
        "confirmations_count", "duplicate_of", "resolved_by_event", "resolved_by", "resolved_at",
        "rejection_kind", "rejected_reason", "rejected_by", "rejected_at", "published_at",
        "photo_flagged", "created_at", "updated_at",
    )  # fmt: skip
    actions = ("reject_reports", "mark_duplicates")

    def has_add_permission(self, request: HttpRequest) -> bool:
        return False

    def has_delete_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        return False

    def has_moderate_permission(self, request: HttpRequest) -> bool:
        """Modérateurs et administrateurs seulement (A7)."""
        user = request.user
        allowed = (User.Role.MODERATOR, User.Role.ADMIN)
        return bool(
            user.is_active and (user.is_superuser or getattr(user, "platform_role", "") in allowed)
        )

    @admin.display(description="Photo")
    def photo_preview(self, report: Report) -> str:
        media = services.photo(report)
        url = public_url(media.thumb_key) if media is not None else None
        if not url:
            return "—"
        return format_html('<img src="{}" alt="" style="max-width:240px;border-radius:8px">', url)

    def _apply(
        self, request: HttpRequest, queryset: QuerySet[Report], title: str, form: forms.Form,
        action: str, run: Any,
    ) -> HttpResponse | None:  # fmt: skip
        pending = queryset.filter(status__in=services.ACTIVE)
        if not pending.exists():
            self.message_user(
                request, "Aucun signalement sélectionné n’est ouvert.", messages.WARNING
            )
            return None
        if "apply" in request.POST and form.is_valid():
            done = 0
            for report in pending:
                try:
                    run(report, form.cleaned_data)
                    done += 1
                except ApiError as error:
                    self.message_user(request, f"{report} : {error.message}", messages.ERROR)
            if done:
                self.message_user(request, f"{done} signalement(s) traité(s).", messages.SUCCESS)
            return None
        context = {
            **self.admin_site.each_context(request),
            "title": title,
            "reports": pending,
            "form": form,
            "action": action,
        }
        return TemplateResponse(request, "admin/reports/report/moderate.html", context)

    @admin.action(description="Rejeter le signalement", permissions=["moderate"])
    def reject_reports(
        self, request: HttpRequest, queryset: QuerySet[Report]
    ) -> HttpResponse | None:
        actor: User = request.user  # type: ignore[assignment]
        form = RejectForm(request.POST if "apply" in request.POST else None)
        return self._apply(
            request, queryset, "Rejeter des signalements", form, "reject_reports",
            lambda report, data: services.reject(
                report.pk, actor, kind=data["kind"], reason=data["reason"]
            ),
        )  # fmt: skip

    @admin.action(description="Marquer comme doublon", permissions=["moderate"])
    def mark_duplicates(
        self, request: HttpRequest, queryset: QuerySet[Report]
    ) -> HttpResponse | None:
        actor: User = request.user  # type: ignore[assignment]
        form = DuplicateForm(request.POST if "apply" in request.POST else None)
        return self._apply(
            request, queryset, "Marquer des doublons", form, "mark_duplicates",
            lambda report, data: services.mark_duplicate(report.pk, actor, data["original"]),
        )  # fmt: skip


@admin.register(ReportConfirmation)
class ReportConfirmationAdmin(ReadOnlyAdmin):
    list_display = ("report", "user", "created_at")
