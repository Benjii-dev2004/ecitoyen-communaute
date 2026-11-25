"""A8.7 — signalements : création avec photo, confirmations sur place, résolution par une séance
ou par une action avec photo « après », rejet pour abus et doublons (modération)."""

from dataclasses import dataclass
from datetime import datetime, timedelta
from uuid import UUID
from zoneinfo import ZoneInfo

from django.contrib.gis.db.models.functions import Distance
from django.contrib.gis.geos import Point, Polygon
from django.db import IntegrityError, transaction
from django.db.models import QuerySet
from django.utils import timezone
from django.utils.translation import gettext as _

from apps.audit import services as audit
from apps.communities.models import Membership
from apps.core.errors import ApiError
from apps.geo import services as geo
from apps.geo.models import Quartier
from apps.notifications import services as notifications
from apps.parameters.services import get_int
from apps.reports.models import Report, ReportConfirmation
from apps.uploads import services as uploads
from apps.uploads.models import Media
from apps.users.models import User

NIAMEY = ZoneInfo("Africa/Niamey")
DAILY_LIMIT = 10  # RG-SIG-04
ABUSE_LIMIT = 3  # RG-SIG-06
BAN_DURATION = timedelta(days=30)
# Décision du porteur : on confirme ce qu'on voit, sur place.
CONFIRM_RADIUS_M = 500
# B8 — photo prise loin du lieu : signalée au modérateur, sans rejet.
PHOTO_MAX_DISTANCE_M = 500
MAX_LINKED_PER_EVENT = 20
MIN_REASON_LENGTH = 5
ACTIVE = (Report.Status.OPEN, Report.Status.CONFIRMED, Report.Status.IN_PROGRESS)
LISTED = (*ACTIVE, Report.Status.RESOLVED)


@dataclass(frozen=True)
class ReportInput:
    category: str
    description: str
    lat: float
    lng: float
    client_key: UUID | None = None


@dataclass(frozen=True)
class Filters:
    statuses: tuple[str, ...] = LISTED
    categories: tuple[str, ...] = ()
    quartier_id: UUID | None = None
    bbox: tuple[float, float, float, float] | None = None  # ouest, sud, est, nord


@dataclass(frozen=True)
class Permissions:
    is_author: bool = False
    has_confirmed: bool = False
    can_confirm: bool = False
    can_resolve: bool = False
    can_add_photo: bool = False


def _forbidden(message: str) -> ApiError:
    return ApiError("FORBIDDEN", message, 403)


def _not_found() -> ApiError:
    return ApiError("NOT_FOUND", _("Ce signalement est introuvable."), 404)


def _closed() -> ApiError:
    return ApiError("REPORT_CLOSED", _("Ce signalement est déjà clos."), 409)


def _writer(user: User) -> None:
    from apps.users.services import ensure_can_write

    ensure_can_write(user)


def _after_commit(task_name: str, report_id: UUID) -> None:
    """B12 — notifications en tâche de fond, après validation de la transaction."""

    def dispatch() -> None:
        from apps.reports import tasks

        getattr(tasks, task_name).delay(str(report_id))

    transaction.on_commit(dispatch)


def _confirmations_required() -> int:
    return get_int("report.confirmations_required", 3)


def is_moderator(user: User | None) -> bool:
    return user is not None and user.platform_role == User.Role.MODERATOR


def can_resolve(user: User | None, report: Report) -> bool:
    """RG-SIG-05 — un animateur du quartier du signalement, ou un modérateur."""
    from apps.events.services import local_role

    if user is None or not user.is_active:
        return False
    return local_role(user, report.quartier_id) == Membership.Role.ANIMATOR or is_moderator(user)


def _distance_m(report: Report, position: Point) -> float:
    row = (
        Report.objects.filter(pk=report.pk)
        .annotate(distance=Distance("location", position))
        .values_list("distance", flat=True)
        .first()
    )
    return float(row.m) if row is not None else float("inf")


def _locked(report_id: UUID) -> Report:
    """Signalement publié, verrouillé pour la durée de la transaction."""
    report = (
        Report.objects.select_for_update(of=("self",))
        .select_related("quartier")
        .filter(pk=report_id, quartier__is_active=True, published_at__isnull=False)
        .first()
    )
    if report is None:
        raise _not_found()
    return report


def _snapshot(report: Report) -> dict[str, object]:
    return {
        "status": report.status,
        "event": str(report.resolved_by_event_id) if report.resolved_by_event_id else None,
    }


def _settled_status(report: Report) -> str:
    """Statut d'un signalement qui n'est plus pris en charge par une séance."""
    if report.confirmations_count >= _confirmations_required():
        return Report.Status.CONFIRMED
    return Report.Status.OPEN


# --- Blocage après abus (RG-SIG-06, décision du porteur) --------------------------------------


def blocked_until(user: User, now: datetime | None = None) -> datetime | None:
    """3 rejets pour abus bloquent 30 jours ; le compte repart ensuite de zéro."""
    now = now or timezone.now()
    moments = (
        Report.objects.filter(
            author=user, rejection_kind=Report.RejectionKind.ABUSE, rejected_at__isnull=False
        )
        .order_by("rejected_at")
        .values_list("rejected_at", flat=True)
    )
    count, until = 0, None
    for moment in moments:
        if moment is None:
            continue
        count += 1
        if count == ABUSE_LIMIT:
            until, count = moment + BAN_DURATION, 0
    return until if until is not None and until > now else None


# --- Création (SIG-01, RG-SIG-01, RG-SIG-04) --------------------------------------------------


def _day_start(now: datetime) -> datetime:
    return now.astimezone(NIAMEY).replace(hour=0, minute=0, second=0, microsecond=0)


def quartier_at(lat: float, lng: float) -> Quartier:
    """RG-SIG-01 — le quartier vient de la position du problème, pas de celui de l'auteur."""
    located = geo.locate(lat, lng)
    if located.match in ("POLYGON", "NEAREST") and located.quartier is not None:
        return located.quartier
    raise ApiError(
        "OUT_OF_AREA",
        _("Ce lieu n’est dans aucun quartier référencé. Vérifiez la position sur la carte."),
        422,
        [{"field": "lat", "code": "out_of_area"}],
    )


def _by_key(user: User, key: UUID | None) -> Report | None:
    if key is None:
        return None
    return Report.objects.filter(author=user, client_key=key).first()


def create(user: User, data: ReportInput) -> tuple[Report, bool]:
    """Renvoie (signalement, créé). Rejouer la même clé rend le signalement déjà créé (B14)."""
    _writer(user)
    existing = _by_key(user, data.client_key)
    if existing is not None:
        return existing, False
    now = timezone.now()
    until = blocked_until(user, now)
    if until is not None:
        raise ApiError(
            "REPORTS_BLOCKED",
            _(
                "Trois de vos signalements ont été rejetés pour abus : vous pourrez signaler de "
                "nouveau le %(date)s."
            )
            % {"date": until.astimezone(NIAMEY).strftime("%d/%m/%Y")},
            403,
        )
    position = geo.point(data.lat, data.lng)
    quartier = quartier_at(data.lat, data.lng)
    try:
        with transaction.atomic():
            # Verrou de l'auteur : deux envois simultanés ne dépassent pas 10 par jour.
            User.objects.select_for_update().filter(pk=user.pk).first()
            today = Report.objects.filter(author=user, created_at__gte=_day_start(now)).count()
            if today >= DAILY_LIMIT:
                tomorrow = _day_start(now) + timedelta(days=1)
                raise ApiError(
                    "RATE_LIMITED",
                    _("Vous avez envoyé 10 signalements aujourd’hui. Réessayez demain."),
                    429,
                    headers={"Retry-After": str(int((tomorrow - now).total_seconds()))},
                )
            report = Report.objects.create(
                quartier=quartier,
                author=user,
                category=data.category,
                description=data.description.strip(),
                location=position,
                client_key=data.client_key,
                created_at=now,
            )
            audit.record(
                "report.create", "reports.Report", str(report.pk), actor_id=user.pk,
                after={"category": report.category, "quartier": str(quartier.pk)},
            )  # fmt: skip
    except IntegrityError:
        # La même clé envoyée deux fois au même instant : on rend le premier envoi.
        replayed = _by_key(user, data.client_key)
        if replayed is None:
            raise
        return replayed, False
    return report, True


# --- Photos (SIG-01, SIG-05, B8, B16) ---------------------------------------------------------


def authorize_upload(user: User, report: Report, purpose: str) -> None:
    """Photo du problème : son auteur, tant qu'elle n'est pas en ligne. Photo « après » : un
    animateur du quartier ou un modérateur, tant que le signalement n'est pas clos."""
    _writer(user)
    if purpose == Media.Purpose.REPORT:
        if report.author_id != user.pk:
            raise _forbidden(_("Seul l’auteur envoie la photo de son signalement."))
        if report.published_at is not None or report.status not in ACTIVE:
            raise ApiError(
                "REPORT_PHOTO_DONE", _("La photo de ce signalement est déjà en ligne."), 409
            )
        return
    if not can_resolve(user, report):
        raise _forbidden(
            _("Seuls les animateurs du quartier et les modérateurs résolvent un signalement.")
        )
    if report.published_at is None or report.status not in ACTIVE:
        raise _closed()


def photo_ready(media: Media) -> None:
    """La photo du problème est vérifiée : le signalement devient public. Prise à plus de 500 m
    du lieu, elle est signalée au modérateur (B8)."""
    if media.target_id is None or media.purpose != Media.Purpose.REPORT:
        return
    report = Report.objects.filter(pk=media.target_id).first()
    if report is None:
        return
    updates: dict[str, object] = {}
    if report.published_at is None:
        updates["published_at"] = timezone.now()
    if (
        media.exif_location is not None
        and not report.photo_flagged
        and _distance_m(report, media.exif_location) > PHOTO_MAX_DISTANCE_M
    ):
        updates["photo_flagged"] = True
    if updates:
        Report.objects.filter(pk=report.pk).update(**updates, updated_at=timezone.now())


def photo(report: Report) -> Media | None:
    """Photo du problème : la première prête, sinon la dernière envoyée (pour son auteur)."""
    ready = uploads.ready_for(report, Media.Purpose.REPORT).first()
    if ready is not None:
        return ready
    return (
        uploads.attached_to(report)
        .filter(purpose=Media.Purpose.REPORT)
        .order_by("-created_at")
        .first()
    )


# --- Confirmations (SIG-02, RG-SIG-03, CA-SIG-01) ---------------------------------------------


def confirm(user: User, report_id: UUID, *, lat: float, lng: float) -> tuple[Report, bool]:
    """« Moi aussi », sur place. Renvoie (signalement, confirmation nouvelle)."""
    _writer(user)
    position = geo.point(lat, lng)
    with transaction.atomic():
        report = _locked(report_id)
        if report.author_id == user.pk:
            raise _forbidden(_("Vous ne pouvez pas confirmer votre propre signalement."))
        if ReportConfirmation.objects.filter(report=report, user=user).exists():
            return report, False
        if report.status not in ACTIVE:
            raise _closed()
        if _distance_m(report, position) > CONFIRM_RADIUS_M:
            raise ApiError(
                "TOO_FAR",
                _("Vous êtes trop loin : confirmez une fois sur place, à moins de 500 m."),
                422,
                [{"field": "lat", "code": "too_far"}],
            )
        ReportConfirmation.objects.create(report=report, user=user)
        report.confirmations_count = report.confirmations.count()
        became_confirmed = (
            report.status == Report.Status.OPEN
            and report.confirmations_count >= _confirmations_required()
        )
        if became_confirmed:
            report.status = Report.Status.CONFIRMED
        report.save(update_fields=["confirmations_count", "status", "updated_at"])
        if became_confirmed:
            _after_commit("after_report_confirmed", report.pk)
    return report, True


# --- Résolution par une action (SIG-05, RG-SIG-05, CA-SIG-02) ---------------------------------


def resolve(user: User, report_id: UUID) -> Report:
    _writer(user)
    now = timezone.now()
    with transaction.atomic():
        report = _locked(report_id)
        if not can_resolve(user, report):
            raise _forbidden(
                _("Seuls les animateurs du quartier et les modérateurs résolvent un signalement.")
            )
        if report.status not in ACTIVE:
            raise _closed()
        if not uploads.ready_for(report, Media.Purpose.AFTER).exists():
            raise ApiError(
                "AFTER_PHOTO_REQUIRED",
                _("Ajoutez d’abord une photo « après » : elle prouve que le problème est réglé."),
                409,
            )
        before = _snapshot(report)
        report.status = Report.Status.RESOLVED
        report.resolved_at = now
        report.resolved_by = user
        report.resolved_by_event = None
        report.save()
        audit.record(
            "report.resolve", "reports.Report", str(report.pk), actor_id=user.pk, before=before,
            after=_snapshot(report),
        )  # fmt: skip
        _after_commit("after_report_resolved", report.pk)
    return report


# --- Séances (SEA-10, décision du porteur) ----------------------------------------------------


def _release(report: Report) -> None:
    report.resolved_by_event = None
    report.status = _settled_status(report)
    report.save(update_fields=["resolved_by_event", "status", "updated_at"])


def link_to_event(user: User, event_id: UUID, report_ids: list[UUID]) -> list[Report]:
    """L'animateur choisit les signalements que la séance va traiter : ils passent « en cours ».
    La liste envoyée remplace la précédente ; elle est figée dès la clôture de la séance."""
    from apps.events.models import Event
    from apps.events.services import local_role

    _writer(user)
    wanted = set(report_ids)
    if len(wanted) > MAX_LINKED_PER_EVENT:
        raise ApiError(
            "VALIDATION_ERROR",
            _("Une séance traite au plus 20 signalements."),
            422,
            [{"field": "reportIds", "code": "too_many"}],
        )
    with transaction.atomic():
        event = (
            Event.objects.select_for_update().filter(pk=event_id, quartier__is_active=True).first()
        )
        if event is None:
            raise ApiError("NOT_FOUND", _("Cette séance est introuvable."), 404)
        if local_role(user, event.quartier_id) != Membership.Role.ANIMATOR:
            raise _forbidden(_("Seuls les animateurs du quartier gèrent ses séances."))
        if event.status not in (Event.Status.PLANNED, Event.Status.ONGOING):
            raise ApiError(
                "EVENT_CLOSED",
                _("Les signalements d’une séance ne changent plus après sa clôture."),
                409,
            )
        current = Report.objects.select_for_update().filter(
            resolved_by_event=event, status=Report.Status.IN_PROGRESS
        )
        for report in current:
            if report.pk not in wanted:
                _release(report)
        chosen = list(Report.objects.select_for_update().filter(pk__in=wanted))
        if len(chosen) != len(wanted):
            raise _not_found()
        for report in chosen:
            mine = report.resolved_by_event_id == event.pk
            linkable = report.status in (Report.Status.OPEN, Report.Status.CONFIRMED) or (
                report.status == Report.Status.IN_PROGRESS and mine
            )
            if (
                report.quartier_id != event.quartier_id
                or report.published_at is None
                or not linkable
            ):
                raise ApiError(
                    "REPORT_NOT_LINKABLE",
                    _("Choisissez des signalements ouverts du quartier de la séance."),
                    409,
                )
            report.resolved_by_event = event
            report.status = Report.Status.IN_PROGRESS
            report.save(update_fields=["resolved_by_event", "status", "updated_at"])
        audit.record(
            "event.reports", "events.Event", str(event.pk), actor_id=user.pk,
            after={"reports": sorted(str(pk) for pk in wanted)},
        )  # fmt: skip
    return sorted(chosen, key=lambda report: report.created_at)


def settle_for_event(event_id: UUID, now: datetime) -> int:
    """B12 — séance validée : ses signalements sont résolus, ses photos « après » font preuve.
    Séance rejetée ou annulée : ils redeviennent ouverts ou confirmés. Appelé dans la transaction
    qui change le statut de la séance."""
    from apps.events.models import Event

    event = Event.objects.get(pk=event_id)
    linked = list(
        Report.objects.select_for_update().filter(
            resolved_by_event=event, status=Report.Status.IN_PROGRESS
        )
    )
    proven = (
        event.status == Event.Status.VALIDATED
        and uploads.ready_for(event, Media.Purpose.AFTER).exists()
    )
    for report in linked:
        if proven:
            report.status = Report.Status.RESOLVED
            report.resolved_at = now
            report.resolved_by_id = event.created_by_id
            report.save(update_fields=["status", "resolved_at", "resolved_by", "updated_at"])
            _after_commit("after_report_resolved", report.pk)
        else:
            _release(report)
    return len(linked)


# --- Modération (RG-SIG-02, RG-SIG-06, SIG-03) ------------------------------------------------


def _moderated(report_id: UUID) -> Report:
    report = Report.objects.select_for_update().filter(pk=report_id).first()
    if report is None:
        raise _not_found()
    if report.status not in ACTIVE:
        raise _closed()
    return report


def reject(report_id: UUID, actor: User, *, kind: str, reason: str) -> Report:
    """Le signalement et ses photos quittent l'espace public ; les originaux restent privés pour
    la modération. Seul un rejet pour abus compte pour le blocage de l'auteur."""
    reason = reason.strip()
    if len(reason) < MIN_REASON_LENGTH or kind not in Report.RejectionKind.values:
        raise ApiError(
            "VALIDATION_ERROR",
            _("Indiquez le type de rejet et son motif."),
            422,
            [{"field": "reason", "code": "required"}],
        )
    now = timezone.now()
    with transaction.atomic():
        report = _moderated(report_id)
        before = _snapshot(report)
        report.status = Report.Status.REJECTED
        report.rejection_kind = kind
        report.rejected_reason = reason
        report.rejected_by = actor
        report.rejected_at = now
        report.resolved_by_event = None
        report.save()
        for media in uploads.attached_to(report):
            uploads.unpublish(media)
        audit.record(
            "report.reject", "reports.Report", str(report.pk), actor_id=actor.pk, before=before,
            after={"status": report.status, "kind": kind},
        )  # fmt: skip
    return report


def mark_duplicate(report_id: UUID, actor: User, original_id: UUID) -> Report:
    """SIG-03 — le modérateur renvoie vers le signalement déjà connu (la détection automatique
    des doublons proches arrive en V2)."""
    with transaction.atomic():
        report = _moderated(report_id)
        original = (
            Report.objects.filter(pk=original_id, published_at__isnull=False)
            .exclude(status__in=(Report.Status.REJECTED, Report.Status.DUPLICATE))
            .first()
        )
        if original is None or original.pk == report.pk:
            raise ApiError(
                "VALIDATION_ERROR",
                _("Choisissez un autre signalement publié, encore valable."),
                422,
                [{"field": "original", "code": "invalid"}],
            )
        before = _snapshot(report)
        report.status = Report.Status.DUPLICATE
        report.duplicate_of = original
        report.resolved_by_event = None
        report.save()
        audit.record(
            "report.duplicate", "reports.Report", str(report.pk), actor_id=actor.pk,
            before=before, after={"status": report.status, "original": str(original.pk)},
        )  # fmt: skip
    return report


# --- Notifications (A9 « signalement confirmé / résolu ») -------------------------------------


def _tell(report_id: UUID, *, type: str, title: str, verb: str) -> int:
    report = Report.objects.select_related("quartier").get(pk=report_id)
    people = set(report.confirmations.values_list("user_id", flat=True)) | {report.author_id}
    return notifications.notify_many(
        people,
        type=type,
        title=title,
        body=f"« {report.get_category_display()} » à {report.quartier.name} est {verb}.",
        data={"screen": "report", "id": str(report.pk)},
    )


def tell_confirmed(report_id: UUID) -> int:
    return _tell(report_id, type="REPORT_CONFIRMED", title="Signalement confirmé", verb="confirmé")


def tell_resolved(report_id: UUID) -> int:
    return _tell(report_id, type="REPORT_RESOLVED", title="Signalement résolu", verb="résolu")


# --- Lecture (SIG-04, QRT-06, QRT-07) ---------------------------------------------------------


def public_queryset() -> QuerySet[Report]:
    """Ce que tout le monde voit : signalements publiés, jamais leur auteur."""
    return Report.objects.filter(
        published_at__isnull=False, quartier__is_active=True
    ).select_related("quartier")


def search(filters: Filters) -> QuerySet[Report]:
    reports = public_queryset().filter(status__in=filters.statuses)
    if filters.categories:
        reports = reports.filter(category__in=filters.categories)
    if filters.quartier_id is not None:
        reports = reports.filter(quartier_id=filters.quartier_id)
    if filters.bbox is not None:
        reports = reports.filter(location__intersects=Polygon.from_bbox(filters.bbox))
    return reports.order_by("-created_at", "id")


def by_id(report_id: UUID, viewer: User | None) -> Report:
    """Un signalement pas encore publié, ou rejeté, n'est visible que de son auteur et des
    modérateurs."""
    report = (
        Report.objects.select_related("quartier", "resolved_by_event", "duplicate_of")
        .filter(pk=report_id, quartier__is_active=True)
        .first()
    )
    if report is None:
        raise _not_found()
    public = report.published_at is not None and report.status != Report.Status.REJECTED
    if not public and not (
        viewer is not None and (viewer.pk == report.author_id or is_moderator(viewer))
    ):
        raise _not_found()
    return report


def of_event(event_id: UUID) -> QuerySet[Report]:
    return (
        public_queryset()
        .filter(resolved_by_event_id=event_id)
        .exclude(status__in=(Report.Status.REJECTED, Report.Status.DUPLICATE))
        .order_by("created_at", "id")
    )


def mine(user: User) -> QuerySet[Report]:
    return Report.objects.filter(author=user).select_related("quartier").order_by("-created_at")


def permissions(viewer: User | None, report: Report) -> Permissions:
    if viewer is None or not viewer.is_active:
        return Permissions()
    author = viewer.pk == report.author_id
    confirmed = ReportConfirmation.objects.filter(report=report, user=viewer).exists()
    published = report.published_at is not None
    active = report.status in ACTIVE
    return Permissions(
        is_author=author,
        has_confirmed=confirmed,
        can_confirm=published and active and not author and not confirmed,
        can_resolve=published and active and can_resolve(viewer, report),
        can_add_photo=author and not published and active,
    )
