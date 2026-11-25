from datetime import datetime
from typing import Literal
from uuid import UUID

from django.contrib.contenttypes.models import ContentType
from pydantic import Field

from apps.core.schemas import ApiSchema
from apps.geo.schemas import LatLng, QuartierRef
from apps.parameters.services import get_int
from apps.reports import services
from apps.reports.models import Report
from apps.uploads import services as uploads
from apps.uploads.models import Media
from apps.uploads.storage import public_url
from apps.users.models import User

ReportCategory = Literal["DECHETS", "CANIVEAU", "ECLAIRAGE", "EAU", "VOIRIE", "AUTRE"]
ReportStatus = Literal["OPEN", "CONFIRMED", "IN_PROGRESS", "RESOLVED", "REJECTED", "DUPLICATE"]
PhotoStatus = Literal["MISSING", "PENDING_UPLOAD", "PROCESSING", "READY", "REJECTED"]
RejectionKind = Literal["ABUSE", "PERSON_VISIBLE", "NOT_RELEVANT"]


class ReportIn(ApiSchema):
    category: ReportCategory
    description: str = Field("", max_length=280, description="Facultative (SIG-01).")
    lat: float = Field(ge=-90, le=90)
    lng: float = Field(ge=-180, le=180)

    def to_input(self, client_key: UUID | None) -> services.ReportInput:
        return services.ReportInput(**self.model_dump(), client_key=client_key)


class ConfirmIn(ApiSchema):
    lat: float = Field(ge=-90, le=90, description="Position du téléphone au moment de confirmer.")
    lng: float = Field(ge=-180, le=180)


class EventReportsIn(ApiSchema):
    report_ids: list[UUID] = Field(max_length=services.MAX_LINKED_PER_EVENT)


class ReportPhotoOut(ApiSchema):
    id: UUID
    url: str | None
    thumb_url: str | None

    @classmethod
    def of(cls, media: Media) -> "ReportPhotoOut":
        return cls(
            id=media.id, url=public_url(media.public_key), thumb_url=public_url(media.thumb_key)
        )


class EventRef(ApiSchema):
    id: UUID
    title: str


class ReportSummaryOut(ApiSchema):
    """Jamais l'auteur (décision du porteur), ni son numéro."""

    id: UUID
    category: ReportCategory
    status: ReportStatus
    description: str
    location: LatLng
    quartier: QuartierRef
    created_at: datetime
    confirmations_count: int
    thumb_url: str | None

    @classmethod
    def of(cls, report: Report, thumb: Media | None) -> "ReportSummaryOut":
        quartier = report.quartier
        return cls(
            id=report.id,
            category=report.category,  # type: ignore[arg-type]
            status=report.status,  # type: ignore[arg-type]
            description=report.description,
            location=LatLng(lat=report.location.y, lng=report.location.x),
            quartier=QuartierRef(id=quartier.id, slug=quartier.slug, name=quartier.name),
            created_at=report.created_at,
            confirmations_count=report.confirmations_count,
            thumb_url=public_url(thumb.thumb_key) if thumb is not None else None,
        )

    @classmethod
    def many(cls, reports: list[Report]) -> list["ReportSummaryOut"]:
        """Une seule requête pour les miniatures de toute la page."""
        photos: dict[UUID, Media] = {}
        if reports:
            ready = Media.objects.filter(
                target_type=ContentType.objects.get_for_model(Report),
                target_id__in=[report.pk for report in reports],
                purpose=Media.Purpose.REPORT,
                status=Media.Status.READY,
            ).order_by("-received_at")
            photos = {media.target_id: media for media in ready if media.target_id is not None}
        return [cls.of(report, photos.get(report.pk)) for report in reports]


class ReportPageOut(ApiSchema):
    items: list[ReportSummaryOut]
    next_cursor: str | None


class ReportPermissionsOut(ApiSchema):
    is_author: bool
    has_confirmed: bool
    can_confirm: bool
    can_resolve: bool
    can_add_photo: bool = Field(description="L'auteur peut (re)envoyer la photo du problème.")


class ReportOut(ReportSummaryOut):
    photo: ReportPhotoOut | None
    photo_status: PhotoStatus = Field(description="Pour l'auteur : où en est la photo envoyée.")
    photo_rejection: str | None
    after_photos: list[ReportPhotoOut]
    confirmations_required: int
    published: bool
    resolved_at: datetime | None
    resolved_by_event: EventRef | None = Field(description="Séance qui traite ou a résolu.")
    duplicate_of: UUID | None
    rejection_kind: RejectionKind | None = Field(description="Visible de l'auteur seulement.")
    rejected_reason: str | None
    permissions: ReportPermissionsOut

    @classmethod
    def build(cls, report: Report, viewer: User | None) -> "ReportOut":
        media = services.photo(report)
        ready = media if media is not None and media.status == Media.Status.READY else None
        allowed = services.permissions(viewer, report)
        mine = allowed.is_author or services.is_moderator(viewer)
        rejected = mine and report.status == Report.Status.REJECTED
        event = report.resolved_by_event
        photo_rejection = None
        if mine and media is not None and media.status == Media.Status.REJECTED:
            photo_rejection = uploads.rejection_message(media.rejection_reason)
        status: str = "READY" if ready is not None else "MISSING"
        if mine and media is not None:
            status = media.status
        return cls(
            **ReportSummaryOut.of(report, ready).model_dump(),
            photo=ReportPhotoOut.of(ready) if ready is not None and ready.public_key else None,
            photo_status=status,  # type: ignore[arg-type]
            photo_rejection=photo_rejection,
            after_photos=[
                ReportPhotoOut.of(item)
                for item in uploads.ready_for(report, Media.Purpose.AFTER)
                if item.public_key
            ],
            confirmations_required=get_int("report.confirmations_required", 3),
            published=report.published_at is not None,
            resolved_at=report.resolved_at,
            resolved_by_event=EventRef(id=event.id, title=event.title) if event else None,
            duplicate_of=report.duplicate_of_id,
            rejection_kind=report.rejection_kind if rejected else None,  # type: ignore[arg-type]
            rejected_reason=report.rejected_reason if rejected else None,
            permissions=ReportPermissionsOut(**allowed.__dict__),
        )


class MyReportOut(ReportSummaryOut):
    published: bool

    @classmethod
    def many_mine(cls, reports: list[Report]) -> list["MyReportOut"]:
        summaries = ReportSummaryOut.many(reports)
        return [
            cls(**summary.model_dump(), published=report.published_at is not None)
            for summary, report in zip(summaries, reports, strict=True)
        ]
