from typing import Any

from django import forms
from django.contrib import messages
from django.db.models import QuerySet
from django.http import HttpRequest, HttpResponse
from django.template.response import TemplateResponse

from apps.core.admin import BaseAdmin, ReadOnlyAdmin, ReadOnlyInline, admin
from apps.core.errors import ApiError
from apps.events import services
from apps.events.models import Event, EventParticipant, EventReview
from apps.users.models import User


class ParticipantInline(ReadOnlyInline):
    model = EventParticipant
    fields = ("user", "registered_at", "checked_in_at", "checkin_offline", "counts_for_score")


class ModerationForm(forms.Form):
    """SEA-09 — le modérateur tranche : la décision est inscrite comme une revue."""

    decision = forms.ChoiceField(
        label="Décision", choices=(("approve", "Valider"), ("reject", "Rejeter"))
    )
    cleanliness = forms.IntegerField(
        label="Note de propreté (1 à 5)", min_value=1, max_value=5, required=False
    )
    comment = forms.CharField(label="Motif", min_length=5, widget=forms.Textarea)

    def clean(self) -> dict[str, Any]:
        cleaned: dict[str, Any] = super().clean() or {}
        if cleaned.get("decision") == "approve" and not cleaned.get("cleanliness"):
            self.add_error("cleanliness", "Indiquez la note de propreté pour valider.")
        return cleaned


@admin.register(Event)
class EventAdmin(BaseAdmin):
    """Le cycle de vie suit les règles de l'application (A8.6) : le back-office consulte et,
    pour les séances en file de modération, tranche par une action dédiée."""

    list_display = (
        "title", "quartier", "type", "starts_at", "status", "moderation_reason", "photo_flagged",
        "counts_for_ranking",
    )  # fmt: skip
    list_filter = ("moderation_reason", "photo_flagged", "status", "type", "counts_for_ranking")
    search_fields = ("title", "quartier__name")
    date_hierarchy = "starts_at"
    exclude = ("checkin_secret",)
    readonly_fields = (
        "quartier", "project", "location", "starts_at", "ends_at", "status", "counts_for_ranking",
        "created_by", "closed_at", "validated_at", "moderation_reason", "moderation_requested_at",
        "photo_flagged", "reminded_day_before_at", "reminded_hour_before_at", "created_at",
        "updated_at",
    )  # fmt: skip
    inlines = (ParticipantInline,)
    actions = ("moderate_events",)

    def has_add_permission(self, request: HttpRequest) -> bool:
        return False

    def has_delete_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        return False

    def has_moderate_permission(self, request: HttpRequest) -> bool:
        """SEA-09 — modérateurs et administrateurs seulement."""
        user = request.user
        allowed = (User.Role.MODERATOR, User.Role.ADMIN)
        return bool(
            user.is_active and (user.is_superuser or getattr(user, "platform_role", "") in allowed)
        )

    @admin.action(description="Trancher la modération de la séance", permissions=["moderate"])
    def moderate_events(
        self, request: HttpRequest, queryset: QuerySet[Event]
    ) -> HttpResponse | None:
        pending = queryset.filter(status=Event.Status.DONE).exclude(moderation_reason="")
        if not pending.exists():
            self.message_user(request, "Aucune séance sélectionnée n’attend.", messages.WARNING)
            return None
        form = ModerationForm(request.POST if "apply" in request.POST else None)
        if "apply" in request.POST and form.is_valid():
            done = 0
            for event in pending:
                try:
                    services.moderate(
                        event.pk,
                        request.user,  # type: ignore[arg-type]
                        approve=form.cleaned_data["decision"] == "approve",
                        cleanliness=form.cleaned_data.get("cleanliness"),
                        comment=form.cleaned_data["comment"],
                    )
                    done += 1
                except ApiError as error:
                    self.message_user(request, f"{event} : {error.message}", messages.ERROR)
            if done:
                self.message_user(request, f"{done} séance(s) tranchée(s).", messages.SUCCESS)
            return None
        context = {
            **self.admin_site.each_context(request),
            "title": "Modérer des séances",
            "events": pending,
            "form": form,
            "action": "moderate_events",
        }
        return TemplateResponse(request, "admin/events/event/moderate.html", context)


@admin.register(EventParticipant)
class EventParticipantAdmin(ReadOnlyAdmin):
    list_display = ("event", "user", "registered_at", "checked_in_at", "counts_for_score")
    list_filter = ("checkin_offline", "counts_for_score")


@admin.register(EventReview)
class EventReviewAdmin(ReadOnlyAdmin):
    list_display = ("event", "reviewer", "is_valid", "cleanliness_score", "submitted_at")
    list_filter = ("is_valid", "cleanliness_score")
