from apps.core.admin import BaseAdmin, ReadOnlyAdmin, ReadOnlyInline, admin
from apps.events.models import Event, EventParticipant, EventReview


class ParticipantInline(ReadOnlyInline):
    model = EventParticipant
    fields = ("user", "registered_at", "checked_in_at", "checkin_offline", "counts_for_score")


@admin.register(Event)
class EventAdmin(BaseAdmin):
    list_display = ("title", "quartier", "type", "starts_at", "status", "counts_for_ranking")
    list_filter = ("status", "type", "counts_for_ranking", "quartier")
    search_fields = ("title", "quartier__name")
    date_hierarchy = "starts_at"
    autocomplete_fields = ("quartier", "project", "created_by")
    readonly_fields = ("created_at", "updated_at")
    inlines = (ParticipantInline,)


@admin.register(EventParticipant)
class EventParticipantAdmin(ReadOnlyAdmin):
    list_display = ("event", "user", "registered_at", "checked_in_at", "counts_for_score")
    list_filter = ("checkin_offline", "counts_for_score")


@admin.register(EventReview)
class EventReviewAdmin(ReadOnlyAdmin):
    list_display = ("event", "reviewer", "is_valid", "cleanliness_score", "submitted_at")
    list_filter = ("is_valid", "cleanliness_score")
