from datetime import datetime, timedelta
from typing import Literal
from uuid import UUID

from django.db.models import Avg
from pydantic import AwareDatetime, Field

from apps.core.schemas import ApiSchema
from apps.events import services
from apps.events.models import Event, EventParticipant, EventReview
from apps.geo.schemas import LatLng, QuartierRef
from apps.parameters.services import get_int
from apps.payments.schemas import ProjectRef
from apps.uploads import services as uploads
from apps.uploads.models import Media
from apps.uploads.storage import public_url
from apps.users.models import User

EventType = Literal["SALUBRITE", "PLANTATION", "REPARATION", "SENSIBILISATION", "AUTRE"]
EventStatus = Literal["PLANNED", "ONGOING", "DONE", "VALIDATED", "REJECTED", "CANCELLED"]


class EventIn(ApiSchema):
    type: EventType
    title: str = Field(min_length=3, max_length=140)
    description: str = Field("", max_length=4000)
    address: str = Field("", max_length=255)
    lat: float = Field(ge=-90, le=90)
    lng: float = Field(ge=-180, le=180)
    starts_at: AwareDatetime
    ends_at: AwareDatetime
    max_participants: int | None = Field(None, gt=0, le=10_000)
    equipment: str = Field("", max_length=2000)
    project_id: UUID | None = None

    def to_input(self) -> services.EventInput:
        return services.EventInput(**self.model_dump())


class EventPatchIn(ApiSchema):
    """Champs absents : inchangés."""

    type: EventType | None = None
    title: str | None = Field(None, min_length=3, max_length=140)
    description: str | None = Field(None, max_length=4000)
    address: str | None = Field(None, max_length=255)
    lat: float | None = Field(None, ge=-90, le=90)
    lng: float | None = Field(None, ge=-180, le=180)
    starts_at: AwareDatetime | None = None
    ends_at: AwareDatetime | None = None
    max_participants: int | None = Field(None, gt=0, le=10_000)
    equipment: str | None = Field(None, max_length=2000)
    project_id: UUID | None = None

    def to_input(self) -> services.EventInput:
        return services.EventInput(**self.model_dump())


class CheckinIn(ApiSchema):
    code: str = Field(pattern=r"^\d{6}$", description="Code à 6 chiffres du QR.")
    lat: float = Field(ge=-90, le=90)
    lng: float = Field(ge=-180, le=180)
    offline: bool = Field(False, description="Pointage enregistré hors ligne, envoyé plus tard.")
    device_time: AwareDatetime | None = Field(None, description="Heure du scan, si hors ligne.")


class CloseIn(ApiSchema):
    accept_late: bool = Field(
        False, description="Clôturer avec des photos en retard : un modérateur décidera (SPEC-04)."
    )


class ReviewIn(ApiSchema):
    is_valid: bool
    cleanliness_score: int = Field(ge=1, le=5)
    comment: str = Field("", max_length=1000)


class EventPhotoOut(ApiSchema):
    id: UUID
    url: str | None
    thumb_url: str | None
    late: bool = Field(description="Reçue après la fenêtre de la séance (RG-SEA-07, SPEC-04).")

    @classmethod
    def of(cls, event: Event, media: Media) -> "EventPhotoOut":
        return cls(
            id=media.id,
            url=public_url(media.public_key),
            thumb_url=public_url(media.thumb_key),
            late=services.is_late(event, media),
        )


class EventPermissionsOut(ApiSchema):
    can_edit: bool
    can_cancel: bool
    can_show_code: bool
    can_close: bool
    can_upload_photos: bool
    can_register: bool
    can_unregister: bool
    can_check_in: bool
    can_link_reports: bool = Field(description="SEA-10 : choisir les signalements traités.")


class ParticipationOut(ApiSchema):
    """Ma participation ; les noms des participants ne sont jamais publics (RG-QRT-06)."""

    registered: bool
    checked_in: bool
    offline: bool
    counts_for_score: bool

    @classmethod
    def of(cls, participant: EventParticipant | None) -> "ParticipationOut":
        if participant is None:
            return cls(registered=False, checked_in=False, offline=False, counts_for_score=False)
        return cls(
            registered=True,
            checked_in=participant.checked_in_at is not None,
            offline=participant.checkin_offline,
            counts_for_score=participant.counts_for_score,
        )


def _ref(event: Event) -> QuartierRef:
    quartier = event.quartier
    return QuartierRef(id=quartier.id, slug=quartier.slug, name=quartier.name)


class EventSummaryOut(ApiSchema):
    id: UUID
    type: EventType
    title: str
    status: EventStatus
    starts_at: datetime
    ends_at: datetime
    address: str
    quartier: QuartierRef
    registered_count: int
    present_count: int
    max_participants: int | None
    counts_for_ranking: bool

    @classmethod
    def of(cls, event: Event) -> "EventSummaryOut":
        return cls(
            id=event.id,
            type=event.type,  # type: ignore[arg-type]
            title=event.title,
            status=event.status,  # type: ignore[arg-type]
            starts_at=event.starts_at,
            ends_at=event.ends_at,
            address=event.address,
            quartier=_ref(event),
            registered_count=getattr(event, "registered", 0),
            present_count=getattr(event, "present", 0),
            max_participants=event.max_participants,
            counts_for_ranking=event.counts_for_ranking,
        )


class EventPageOut(ApiSchema):
    items: list[EventSummaryOut]
    next_cursor: str | None


class EventOut(EventSummaryOut):
    """Jamais le secret du QR, ni le nom ou la position d'un participant."""

    description: str
    location: LatLng
    equipment: str
    created_by: str = Field(description="Nom de l'animateur (rôle public, RG-ROL-05).")
    project: ProjectRef | None
    before_photos: list[EventPhotoOut]
    after_photos: list[EventPhotoOut]
    closed_at: datetime | None
    validated_at: datetime | None
    moderation_pending: bool
    cleanliness_score: float | None = Field(description="Note moyenne des revues, de 1 à 5.")
    min_attendance: int
    min_before_photos: int
    min_after_photos: int
    participation: ParticipationOut
    permissions: EventPermissionsOut

    @classmethod
    def build(cls, event: Event, viewer: User | None) -> "EventOut":
        summary = EventSummaryOut.of(event)
        before, after = services.minimum_photos()
        score = None
        if event.status == Event.Status.VALIDATED:
            average = event.reviews.filter(
                is_valid=True, cleanliness_score__isnull=False
            ).aggregate(value=Avg("cleanliness_score"))["value"]
            score = round(float(average), 1) if average is not None else None
        allowed = services.permissions(viewer, event)
        return cls(
            **summary.model_dump(),
            description=event.description,
            location=LatLng(lat=event.location.y, lng=event.location.x),
            equipment=event.equipment,
            created_by=event.created_by.full_name,
            project=ProjectRef(
                id=event.project.id, slug=event.project.slug, title=event.project.title
            )
            if event.project
            else None,
            before_photos=[
                EventPhotoOut.of(event, media)
                for media in uploads.ready_for(event, Media.Purpose.BEFORE)
            ],
            after_photos=[
                EventPhotoOut.of(event, media)
                for media in uploads.ready_for(event, Media.Purpose.AFTER)
            ],
            closed_at=event.closed_at,
            validated_at=event.validated_at,
            moderation_pending=bool(event.moderation_reason),
            cleanliness_score=score,
            min_attendance=get_int("event.min_attendance", 5),
            min_before_photos=before,
            min_after_photos=after,
            participation=ParticipationOut.of(services.participation(viewer, event)),
            permissions=EventPermissionsOut(**allowed.__dict__),
        )


class CheckinCodeOut(ApiSchema):
    code: str
    expires_in: int = Field(description="Secondes avant le prochain code.")
    period: int = services.CODE_PERIOD_SECONDS


class MyEventOut(ApiSchema):
    id: UUID
    type: EventType
    title: str
    status: EventStatus
    starts_at: datetime
    quartier: QuartierRef
    checked_in: bool
    offline: bool

    @classmethod
    def of(cls, participant: EventParticipant) -> "MyEventOut":
        event = participant.event
        return cls(
            id=event.id,
            type=event.type,  # type: ignore[arg-type]
            title=event.title,
            status=event.status,  # type: ignore[arg-type]
            starts_at=event.starts_at,
            quartier=_ref(event),
            checked_in=participant.checked_in_at is not None,
            offline=participant.checkin_offline,
        )


class ReviewItemOut(ApiSchema):
    id: UUID
    type: EventType
    title: str
    quartier: QuartierRef
    starts_at: datetime
    closed_at: datetime | None
    present_count: int
    second_review: bool = Field(description="Une première revue a jugé la séance invalide.")


class ClaimOut(ApiSchema):
    event_id: UUID
    claimed_at: datetime
    expires_at: datetime

    @classmethod
    def of(cls, review: EventReview) -> "ClaimOut":
        return cls(
            event_id=review.event_id,
            claimed_at=review.claimed_at,
            expires_at=review.claimed_at + timedelta(seconds=services.CLAIM_TTL.total_seconds()),
        )


class ReviewQueueOut(ApiSchema):
    items: list[ReviewItemOut]
    claim: ClaimOut | None = Field(description="La revue que j'ai prise, s'il y en a une.")

    @classmethod
    def of(cls, events: list[Event], claim: EventReview | None) -> "ReviewQueueOut":
        return cls(
            items=[
                ReviewItemOut(
                    id=event.id,
                    type=event.type,  # type: ignore[arg-type]
                    title=event.title,
                    quartier=_ref(event),
                    starts_at=event.starts_at,
                    closed_at=event.closed_at,
                    present_count=getattr(event, "present", 0),
                    second_review=services.is_second_review(event),
                )
                for event in events
            ],
            claim=ClaimOut.of(claim) if claim else None,
        )
