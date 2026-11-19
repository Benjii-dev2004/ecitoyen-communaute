"""Votes : consultables, jamais modifiables. Les bulletins ne portent aucune personne (B4.11)."""

from apps.core.admin import ReadOnlyAdmin, ReadOnlyInline, admin
from apps.polls.models import Poll, PollOption, PollParticipation, PollVote


class PollOptionInline(ReadOnlyInline):
    model = PollOption
    fields = ("label", "candidate")
    show_change_link = False


@admin.register(Poll)
class PollAdmin(ReadOnlyAdmin):
    list_display = ("question", "quartier", "kind", "status", "result", "closes_at")
    list_filter = ("status", "kind", "result")
    search_fields = ("question",)
    inlines = (PollOptionInline,)


@admin.register(PollParticipation)
class PollParticipationAdmin(ReadOnlyAdmin):
    list_display = ("poll", "voter", "voted_on")


@admin.register(PollVote)
class PollVoteAdmin(ReadOnlyAdmin):
    list_display = ("poll", "option")
    list_filter = ("poll",)
