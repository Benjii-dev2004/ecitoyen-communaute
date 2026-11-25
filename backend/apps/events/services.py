"""A8.6 et B8 — séances : création, inscription, présence par QR rotatif et GPS (en ligne ou hors
ligne), photos, clôture, revue croisée et modération."""

import hmac
from dataclasses import dataclass
from datetime import datetime, timedelta
from uuid import UUID
from zoneinfo import ZoneInfo

from django.contrib.gis.db.models.functions import Distance
from django.contrib.gis.geos import Point
from django.db import IntegrityError, transaction
from django.db.models import Count, Exists, OuterRef, Q, QuerySet
from django.utils import timezone
from django.utils.translation import gettext as _
from django_otp.oath import hotp

from apps.audit import services as audit
from apps.communities.models import Follow, Membership
from apps.communities.services import is_verified
from apps.core.errors import ApiError
from apps.core.ratelimit import hit
from apps.events.models import Event, EventParticipant, EventReview
from apps.geo import services as geo
from apps.geo.models import Quartier
from apps.notifications import services as notifications
from apps.notifications.sms_texts import event_reminder_text
from apps.parameters.services import get_int, get_setting
from apps.projects.models import Project
from apps.uploads import services as uploads
from apps.uploads.models import Media
from apps.users.models import User

NIAMEY = ZoneInfo("Africa/Niamey")
CODE_PERIOD_SECONDS = 30
CHECKIN_OPENS_BEFORE = timedelta(minutes=30)
CHECKIN_CLOSES_AFTER = timedelta(hours=1)
PHOTOS_OPEN_BEFORE = timedelta(hours=1)
PHOTOS_ON_TIME_AFTER = timedelta(hours=2)
# SPEC-04 — une photo retardée par le réseau est encore reçue, marquée « en retard ».
PHOTOS_LATE_AFTER = timedelta(hours=24)
OFFLINE_SYNC_WITHIN = timedelta(hours=24)
DEVICE_CLOCK_TOLERANCE = timedelta(minutes=2)
MIN_DURATION, MAX_DURATION = timedelta(minutes=30), timedelta(hours=8)
RANKING_NOTICE = timedelta(hours=24)
RANKED_PER_WEEK = 3
NEW_ACCOUNT_WINDOW = timedelta(hours=24)
PHOTO_MAX_DISTANCE_M = 500
CHECKIN_TRIES, CHECKIN_TRIES_WINDOW = 10, 300
CLAIM_TTL = timedelta(hours=24)
NO_REVIEW_AFTER = timedelta(hours=72)
REVIEWER_SENIORITY = timedelta(days=30)
MIN_COMMENT_LENGTH = 5
OPEN_STATES = (Event.Status.PLANNED, Event.Status.ONGOING)
# RG-SEA-05 — une présence hors ligne peut arriver après la clôture, dans les 24 h.
OFFLINE_STATES = (*OPEN_STATES, Event.Status.DONE, Event.Status.VALIDATED)


@dataclass
class EventInput:
    """Champs d'une séance ; `None` = inchangé lors d'une modification."""

    type: str | None = None
    title: str | None = None
    description: str | None = None
    address: str | None = None
    lat: float | None = None
    lng: float | None = None
    starts_at: datetime | None = None
    ends_at: datetime | None = None
    max_participants: int | None = None
    equipment: str | None = None
    project_id: UUID | None = None


@dataclass(frozen=True)
class Permissions:
    """Ce que la personne peut faire ; le serveur le vérifie de nouveau à chaque action."""

    can_edit: bool = False
    can_cancel: bool = False
    can_show_code: bool = False
    can_close: bool = False
    can_upload_photos: bool = False
    can_register: bool = False
    can_unregister: bool = False
    can_check_in: bool = False
    can_link_reports: bool = False


@dataclass(frozen=True)
class PhotoCounts:
    on_time: int
    with_late: int


# --- Rôles (A7) -------------------------------------------------------------------------------


def local_role(user: User | None, quartier_id: UUID) -> str | None:
    """Rôle en cours dans ce quartier (mandat non échu), ou None hors de son quartier."""
    if user is None:
        return None
    membership = Membership.objects.filter(user=user, quartier_id=quartier_id).first()
    if membership is None:
        return None
    if membership.role_until is not None and membership.role_until < timezone.localdate():
        return Membership.Role.MEMBER
    return membership.role


def _forbidden(message: str) -> ApiError:
    return ApiError("FORBIDDEN", message, 403)


def _writer(user: User) -> None:
    from apps.users.services import ensure_can_write

    ensure_can_write(user)


def _is_animator(user: User | None, event: Event) -> bool:
    return local_role(user, event.quartier_id) == Membership.Role.ANIMATOR


def _is_moderator(user: User | None) -> bool:
    return user is not None and user.platform_role == User.Role.MODERATOR


def _require_animator(user: User, quartier_id: UUID) -> None:
    _writer(user)
    if local_role(user, quartier_id) != Membership.Role.ANIMATOR:
        raise _forbidden(_("Seuls les animateurs du quartier gèrent ses séances."))


def _require_host(user: User, event: Event) -> None:
    """A7 — QR et clôture : un animateur du quartier, ou un modérateur."""
    _writer(user)
    if not _is_animator(user, event) and not _is_moderator(user):
        raise _forbidden(_("Seuls les animateurs du quartier gèrent ses séances."))


# --- Création et modification (SEA-01, RG-SEA-01, RG-SEA-02) ----------------------------------


def _week_bounds(moment: datetime) -> tuple[datetime, datetime]:
    local = moment.astimezone(NIAMEY)
    monday = (local - timedelta(days=local.weekday())).replace(
        hour=0, minute=0, second=0, microsecond=0
    )
    return monday, monday + timedelta(days=7)


def _counts_for_ranking(
    quartier: Quartier, starts_at: datetime, created_at: datetime, exclude: UUID | None = None
) -> bool:
    """RG-QRT-04, RG-SEA-01, RG-SEA-02 — quartier ouvert, créée 24 h avant, 3 par semaine."""
    if quartier.state != Quartier.State.OPEN or starts_at - created_at < RANKING_NOTICE:
        return False
    start, end = _week_bounds(starts_at)
    counted = Event.objects.filter(
        quartier=quartier, counts_for_ranking=True, starts_at__gte=start, starts_at__lt=end
    ).exclude(status__in=(Event.Status.CANCELLED, Event.Status.REJECTED))
    if exclude is not None:
        counted = counted.exclude(pk=exclude)
    return counted.count() < RANKED_PER_WEEK


def _check_dates(starts_at: datetime, ends_at: datetime, now: datetime) -> None:
    if starts_at <= now:
        raise ApiError(
            "VALIDATION_ERROR",
            _("La séance doit commencer dans le futur."),
            422,
            [{"field": "startsAt", "code": "past"}],
        )
    if not MIN_DURATION <= ends_at - starts_at <= MAX_DURATION:
        raise ApiError(
            "VALIDATION_ERROR",
            _("Une séance dure de 30 minutes à 8 heures."),
            422,
            [{"field": "endsAt", "code": "duration"}],
        )


def _project(project_id: UUID | None, quartier_id: UUID) -> Project | None:
    if project_id is None:
        return None
    project = Project.objects.filter(pk=project_id, quartier_id=quartier_id).first()
    if project is None:
        raise ApiError(
            "VALIDATION_ERROR",
            _("Ce projet n’appartient pas à ce quartier."),
            422,
            [{"field": "projectId", "code": "invalid"}],
        )
    return project


def _snapshot(event: Event) -> dict[str, object]:
    return {
        "status": event.status,
        "title": event.title,
        "startsAt": event.starts_at.isoformat(),
        "countsForRanking": event.counts_for_ranking,
    }


def _after_commit(task_name: str, event_id: UUID) -> None:
    """B12 — les réactions partent en tâche de fond, après validation de la transaction."""

    def dispatch() -> None:
        from apps.events import tasks

        getattr(tasks, task_name).delay(str(event_id))

    transaction.on_commit(dispatch)


def create(user: User, data: EventInput) -> Event:
    membership = Membership.objects.filter(user=user).first()
    if membership is None:
        raise _forbidden(_("Seuls les animateurs du quartier gèrent ses séances."))
    _require_animator(user, membership.quartier_id)
    assert data.type and data.title and data.starts_at and data.ends_at
    assert data.lat is not None and data.lng is not None
    now = timezone.now()
    _check_dates(data.starts_at, data.ends_at, now)
    location = geo.point(data.lat, data.lng)
    with transaction.atomic():
        # Verrou du quartier : deux créations simultanées ne dépassent pas 3 séances comptées.
        quartier = Quartier.objects.select_for_update().get(pk=membership.quartier_id)
        event = Event.objects.create(
            quartier=quartier,
            project=_project(data.project_id, quartier.pk),
            type=data.type,
            title=data.title.strip(),
            description=(data.description or "").strip(),
            address=(data.address or "").strip(),
            location=location,
            starts_at=data.starts_at,
            ends_at=data.ends_at,
            max_participants=data.max_participants,
            equipment=(data.equipment or "").strip(),
            counts_for_ranking=_counts_for_ranking(quartier, data.starts_at, now),
            created_by=user,
            created_at=now,
        )
        audit.record(
            "event.create", "events.Event", str(event.pk), actor_id=user.pk,
            after=_snapshot(event),
        )  # fmt: skip
        _after_commit("after_event_created", event.pk)
    return event


def _locked(event_id: UUID) -> Event:
    event = (
        Event.objects.select_for_update(of=("self",))
        .select_related("quartier")
        .filter(pk=event_id, quartier__is_active=True)
        .first()
    )
    if event is None:
        raise ApiError("NOT_FOUND", _("Cette séance est introuvable."), 404)
    return event


def _wrong_state(message: str) -> ApiError:
    return ApiError("EVENT_WRONG_STATE", message, 409)


def update(user: User, event_id: UUID, data: EventInput) -> Event:
    """Une séance se modifie tant qu'elle n'a pas commencé ; un changement d'horaire est
    annoncé aux inscrits et remet les rappels à zéro."""
    with transaction.atomic():
        event = _locked(event_id)
        _require_animator(user, event.quartier_id)
        if event.status != Event.Status.PLANNED:
            raise _wrong_state(_("Seule une séance prévue peut être modifiée."))
        before = _snapshot(event)
        starts_at = data.starts_at or event.starts_at
        ends_at = data.ends_at or event.ends_at
        moved = starts_at != event.starts_at or ends_at != event.ends_at
        if moved:
            _check_dates(starts_at, ends_at, timezone.now())
            event.starts_at, event.ends_at = starts_at, ends_at
            event.counts_for_ranking = _counts_for_ranking(
                event.quartier, starts_at, event.created_at, exclude=event.pk
            )
            event.reminded_day_before_at = event.reminded_hour_before_at = None
        for field in ("type", "max_participants"):
            value = getattr(data, field)
            if value is not None:
                setattr(event, field, value)
        for field in ("title", "description", "address", "equipment"):
            value = getattr(data, field)
            if value is not None:
                setattr(event, field, value.strip())
        if data.lat is not None and data.lng is not None:
            event.location = geo.point(data.lat, data.lng)
        if data.project_id is not None:
            event.project = _project(data.project_id, event.quartier_id)
        event.save()
        audit.record(
            "event.update", "events.Event", str(event.pk), actor_id=user.pk, before=before,
            after=_snapshot(event),
        )  # fmt: skip
        if moved:
            notifications.notify_many(
                event.participants.values_list("user_id", flat=True),
                type="EVENT_CHANGED",
                title="Séance modifiée",
                body=f"« {event.title} » a changé d’horaire : vérifiez la nouvelle date.",
                data={"screen": "event", "id": str(event.pk)},
            )
    return event


def cancel(user: User, event_id: UUID) -> Event:
    with transaction.atomic():
        event = _locked(event_id)
        _require_animator(user, event.quartier_id)
        if event.status != Event.Status.PLANNED:
            raise _wrong_state(_("Seule une séance prévue peut être annulée."))
        before = _snapshot(event)
        event.status = Event.Status.CANCELLED
        event.save(update_fields=["status", "updated_at"])
        from apps.reports import services as reports

        reports.settle_for_event(event.pk, timezone.now())  # SEA-10 : signalements libérés
        audit.record(
            "event.cancel", "events.Event", str(event.pk), actor_id=user.pk, before=before,
            after=_snapshot(event),
        )  # fmt: skip
        notifications.notify_many(
            event.participants.values_list("user_id", flat=True),
            type="EVENT_CANCELLED",
            title="Séance annulée",
            body=f"« {event.title} » est annulée.",
            data={"screen": "event", "id": str(event.pk)},
        )
    return event


# --- Inscription (SEA-02) ---------------------------------------------------------------------


def register(user: User, event_id: UUID) -> EventParticipant:
    _writer(user)
    with transaction.atomic():
        event = _locked(event_id)
        if event.status not in OPEN_STATES:
            raise _wrong_state(_("Les inscriptions à cette séance sont fermées."))
        existing = EventParticipant.objects.filter(event=event, user=user).first()
        if existing is not None:
            return existing
        if (
            event.max_participants is not None
            and event.participants.count() >= event.max_participants
        ):
            raise ApiError("EVENT_FULL", _("Cette séance est complète."), 409)
        return EventParticipant.objects.create(
            event=event, user=user, counts_for_score=_counts_for_score(user, event)
        )


def unregister(user: User, event_id: UUID) -> None:
    _writer(user)
    with transaction.atomic():
        event = _locked(event_id)
        participant = EventParticipant.objects.filter(event=event, user=user).first()
        if participant is None:
            return
        if participant.checked_in_at is not None:
            raise ApiError("ALREADY_CHECKED_IN", _("Votre présence est déjà enregistrée."), 409)
        if event.status != Event.Status.PLANNED:
            raise _wrong_state(_("La séance a commencé : l’inscription ne peut plus être retirée."))
        participant.delete()


# --- Présence : QR rotatif et GPS (SEA-04, SEA-05, B8) ----------------------------------------


def _counter(moment: datetime) -> int:
    return int(moment.timestamp()) // CODE_PERIOD_SECONDS


def code_at(event: Event, moment: datetime) -> str:
    """B8 — code à 6 chiffres (algorithme TOTP, période de 30 s), propre à la séance."""
    return f"{hotp(event.checkin_secret.encode(), _counter(moment), digits=6):06d}"


def _code_is_valid(event: Event, code: str, moment: datetime) -> bool:
    """RG-SEA-03 — fenêtre courante ou précédente : un code de plus de 60 s est refusé."""
    secret = event.checkin_secret.encode()
    counter = _counter(moment)
    valid = False
    for step in (counter, counter - 1):
        valid |= hmac.compare_digest(f"{hotp(secret, step, digits=6):06d}", code)
    return valid


def _in_checkin_window(event: Event, moment: datetime) -> bool:
    return event.starts_at - CHECKIN_OPENS_BEFORE <= moment <= event.ends_at + CHECKIN_CLOSES_AFTER


def current_code(user: User, event_id: UUID) -> tuple[str, int]:
    """RG-SEA-03 — affiché à l'animateur seulement, de 30 min avant à 1 h après la fin."""
    event = Event.objects.filter(pk=event_id, quartier__is_active=True).first()
    if event is None:
        raise ApiError("NOT_FOUND", _("Cette séance est introuvable."), 404)
    _require_host(user, event)
    now = timezone.now()
    if event.status not in OPEN_STATES or not _in_checkin_window(event, now):
        raise ApiError(
            "CHECKIN_CLOSED",
            _("Le code s’affiche de 30 minutes avant le début à 1 heure après la fin."),
            409,
        )
    remaining = CODE_PERIOD_SECONDS - int(now.timestamp()) % CODE_PERIOD_SECONDS
    return code_at(event, now), remaining


def _counts_for_score(user: User, event: Event) -> bool:
    """RG-SEA-06 — un compte créé moins de 24 h avant la séance pointe sans compter au score."""
    return user.date_joined <= event.starts_at - NEW_ACCOUNT_WINDOW


def _distance_m(event: Event, position: Point) -> float:
    row = (
        Event.objects.filter(pk=event.pk)
        .annotate(distance=Distance("location", position))
        .values_list("distance", flat=True)
        .first()
    )
    return float(row.m) if row is not None else float("inf")


def check_in(
    user: User,
    event_id: UUID,
    *,
    code: str,
    lat: float,
    lng: float,
    offline: bool = False,
    device_time: datetime | None = None,
) -> EventParticipant:
    """RG-SEA-04 et RG-SEA-05. Hors ligne, le code est vérifié à l'heure déclarée, qui doit être
    dans la fenêtre de la séance et dater de moins de 24 h."""
    _writer(user)
    tries = hit("checkin", f"{user.pk}:{event_id}", CHECKIN_TRIES, CHECKIN_TRIES_WINDOW)
    if not tries.allowed:
        raise ApiError(
            "RATE_LIMITED",
            _("Trop d’essais. Réessayez dans quelques minutes."),
            429,
            headers={"Retry-After": str(tries.retry_after)},
        )
    now = timezone.now()
    moment = now
    if offline:
        if device_time is None:
            raise ApiError(
                "VALIDATION_ERROR",
                _("L’heure du pointage hors ligne est manquante."),
                422,
                [{"field": "deviceTime", "code": "required"}],
            )
        if device_time > now + DEVICE_CLOCK_TOLERANCE or now - device_time > OFFLINE_SYNC_WITHIN:
            raise ApiError(
                "CHECKIN_SYNC_TOO_LATE",
                _("Ce pointage hors ligne date de plus de 24 h : il ne peut plus être envoyé."),
                409,
            )
        moment = device_time
    position = geo.point(lat, lng)
    with transaction.atomic():
        event = _locked(event_id)
        if event.status not in (OFFLINE_STATES if offline else OPEN_STATES):
            raise ApiError("CHECKIN_CLOSED", _("Le pointage de cette séance est fermé."), 409)
        if not _in_checkin_window(event, moment):
            raise ApiError(
                "CHECKIN_CLOSED",
                _("Le pointage est ouvert de 30 minutes avant le début à 1 heure après la fin."),
                409,
            )
        participant = (
            EventParticipant.objects.select_for_update().filter(event=event, user=user).first()
        )
        if participant is not None and participant.checked_in_at is not None:
            raise ApiError("ALREADY_CHECKED_IN", _("Votre présence est déjà enregistrée."), 409)
        if not _code_is_valid(event, code, moment):
            raise ApiError(
                "CHECKIN_CODE_INVALID",
                _("Ce code n’est plus valable. Scannez le code affiché maintenant."),
                422,
            )
        radius = get_int("event.checkin_radius_m", 300)
        if _distance_m(event, position) > radius:
            raise ApiError(
                "CHECKIN_TOO_FAR",
                _("Vous êtes trop loin du lieu de la séance (%(radius)s m au plus).")
                % {"radius": radius},
                422,
            )
        if participant is None:
            participant = EventParticipant(event=event, user=user)
        participant.checked_in_at = now
        participant.checkin_location = position
        participant.checkin_offline = offline
        participant.device_time = device_time if offline else None
        participant.counts_for_score = _counts_for_score(user, event)
        try:
            with transaction.atomic():
                participant.save()
        except IntegrityError:
            raise ApiError(
                "ALREADY_CHECKED_IN", _("Votre présence est déjà enregistrée."), 409
            ) from None
    return participant


# --- Photos (SEA-06, RG-SEA-07, RG-SEA-08, SPEC-04) -------------------------------------------


def authorize_upload(user: User, event: Event, purpose: str) -> None:
    """B16 — seul un animateur du quartier envoie les photos de sa séance."""
    _require_animator(user, event.quartier_id)
    now = timezone.now()
    if (
        event.status not in OPEN_STATES
        or now < event.starts_at - PHOTOS_OPEN_BEFORE
        or now > event.ends_at + PHOTOS_LATE_AFTER
    ):
        raise ApiError(
            "EVENT_PHOTOS_CLOSED",
            _("Les photos s’envoient d’1 heure avant le début jusqu’à la clôture de la séance."),
            409,
        )


def is_late(event: Event, media: Media) -> bool:
    """RG-SEA-07 — l'heure qui fait foi est celle de réception par le serveur (B8)."""
    received = media.received_at
    return received is None or received > event.ends_at + PHOTOS_ON_TIME_AFTER


def _on_time(event: Event, media: Media) -> bool:
    received = media.received_at
    return (
        received is not None
        and event.starts_at - PHOTOS_OPEN_BEFORE <= received <= event.ends_at + PHOTOS_ON_TIME_AFTER
    )


def photo_counts(event: Event, purpose: str) -> PhotoCounts:
    photos = list(uploads.ready_for(event, purpose))
    return PhotoCounts(
        on_time=sum(1 for media in photos if _on_time(event, media)), with_late=len(photos)
    )


def photo_ready(media: Media) -> None:
    """B8 — position de la photo à plus de 500 m du lieu : signalée au modérateur, sans rejet."""
    if media.exif_location is None or media.target_id is None:
        return
    event = Event.objects.filter(pk=media.target_id).first()
    if event is None or event.photo_flagged:
        return
    if _distance_m(event, media.exif_location) > PHOTO_MAX_DISTANCE_M:
        Event.objects.filter(pk=event.pk).update(photo_flagged=True)


def minimum_photos() -> tuple[int, int]:
    value = get_setting("event.min_photos", {"before": 2, "after": 2})
    if not isinstance(value, dict):
        return 2, 2
    return int(value.get("before", 2)), int(value.get("after", 2))


# --- Clôture (SEA-07, RG-SEA-07) --------------------------------------------------------------


def close(user: User, event_id: UUID, *, accept_late: bool = False) -> Event:
    """Au moins 5 présences et 2 + 2 photos reçues à temps. Si seules des photos en retard
    manquent, l'animateur peut clôturer : la séance part chez un modérateur (SPEC-04)."""
    now = timezone.now()
    with transaction.atomic():
        event = _locked(event_id)
        _require_host(user, event)
        if event.status not in OPEN_STATES or now < event.starts_at:
            raise _wrong_state(_("Seule une séance commencée peut être clôturée."))
        needed = get_int("event.min_attendance", 5)
        present = event.participants.filter(checked_in_at__isnull=False).count()
        if present < needed:
            raise ApiError(
                "EVENT_NOT_ENOUGH_ATTENDANCE",
                _(
                    "Il faut au moins %(needed)s présences pour clôturer "
                    "(%(present)s pour l’instant)."
                )
                % {"needed": needed, "present": present},
                409,
            )
        before_needed, after_needed = minimum_photos()
        before = photo_counts(event, Media.Purpose.BEFORE)
        after = photo_counts(event, Media.Purpose.AFTER)
        on_time = before.on_time >= before_needed and after.on_time >= after_needed
        with_late = before.with_late >= before_needed and after.with_late >= after_needed
        if not with_late:
            raise ApiError(
                "EVENT_PHOTOS_MISSING",
                _("Il faut au moins %(before)s photos avant et %(after)s photos après.")
                % {"before": before_needed, "after": after_needed},
                409,
            )
        if not on_time and not accept_late:
            raise ApiError(
                "EVENT_PHOTOS_LATE",
                _(
                    "Certaines photos sont arrivées après la fenêtre de la séance. Vous pouvez "
                    "clôturer quand même : un modérateur décidera."
                ),
                409,
            )
        previous = _snapshot(event)
        event.status = Event.Status.DONE
        event.closed_at = now
        if not on_time:
            event.moderation_reason = Event.ModerationReason.LATE_PHOTOS
            event.moderation_requested_at = now
        event.save()
        audit.record(
            "event.close", "events.Event", str(event.pk), actor_id=user.pk, before=previous,
            after={**_snapshot(event), "moderation": event.moderation_reason},
        )  # fmt: skip
        if on_time:
            _after_commit("after_event_closed", event.pk)
    return event


# --- Revue croisée (SEA-08, RG-SEA-09, RG-SEA-10) ---------------------------------------------


def _not_eligible() -> ApiError:
    return ApiError(
        "REVIEWER_NOT_ELIGIBLE",
        _("Pour évaluer une séance, il faut être membre vérifié depuis au moins 30 jours."),
        403,
    )


def reviewer_membership(user: User) -> Membership:
    """RG-SEA-09 — membre vérifié depuis au moins 30 jours."""
    _writer(user)
    membership = Membership.objects.filter(user=user).select_related("quartier__commune").first()
    if (
        membership is None
        or not is_verified(membership)
        or membership.verified_at is None
        or membership.verified_at > timezone.now() - REVIEWER_SENIORITY
    ):
        raise _not_eligible()
    return membership


def _active_claims(now: datetime) -> QuerySet[EventReview]:
    return EventReview.objects.filter(submitted_at__isnull=True, claimed_at__gt=now - CLAIM_TTL)


def _last_reviewed_quartier(user: User) -> UUID | None:
    return (
        EventReview.objects.filter(reviewer=user, submitted_at__isnull=False)
        .order_by("-submitted_at")
        .values_list("event__quartier_id", flat=True)
        .first()
    )


def _reviewable(user: User, membership: Membership, now: datetime) -> QuerySet[Event]:
    """File d'un évaluateur : autre quartier de sa commune, sans revue en cours par un autre,
    jamais une séance à laquelle il a participé ni le quartier de sa dernière revue."""
    events = (
        Event.objects.filter(
            status=Event.Status.DONE,
            moderation_reason="",
            quartier__commune_id=membership.quartier.commune_id,
            quartier__is_active=True,
        )
        .exclude(quartier_id=membership.quartier_id)
        .annotate(
            taken=Exists(_active_claims(now).filter(event=OuterRef("pk")).exclude(reviewer=user)),
            mine_done=Exists(
                EventReview.objects.filter(
                    event=OuterRef("pk"), reviewer=user, submitted_at__isnull=False
                )
            ),
            attended=Exists(EventParticipant.objects.filter(event=OuterRef("pk"), user=user)),
        )
        .filter(taken=False, mine_done=False, attended=False)
    )
    last = _last_reviewed_quartier(user)
    return events.exclude(quartier_id=last) if last else events


def review_queue(user: User) -> list[Event]:
    membership = reviewer_membership(user)
    now = timezone.now()
    return list(
        _reviewable(user, membership, now)
        .select_related("quartier")
        .annotate(
            present=Count("participants", filter=Q(participants__checked_in_at__isnull=False))
        )
        .order_by("closed_at", "id")[:50]
    )


def active_claim(user: User) -> EventReview | None:
    return _active_claims(timezone.now()).filter(reviewer=user).select_related("event").first()


def is_second_review(event: Event) -> bool:
    return event.reviews.filter(submitted_at__isnull=False).exists()


def claim(user: User, event_id: UUID) -> EventReview:
    """RG-SEA-09 — la séance est réservée 24 h ; une seule revue en cours à la fois."""
    membership = reviewer_membership(user)
    now = timezone.now()
    with transaction.atomic():
        event = _locked(event_id)
        mine = EventReview.objects.filter(event=event, reviewer=user).first()
        if mine is not None and mine.submitted_at is None and mine.claimed_at > now - CLAIM_TTL:
            return mine
        other = _active_claims(now).filter(reviewer=user).exclude(event=event).exists()
        if other:
            raise ApiError(
                "REVIEW_IN_PROGRESS", _("Terminez d’abord la revue que vous avez prise."), 409
            )
        if _active_claims(now).filter(event=event).exclude(reviewer=user).exists():
            raise ApiError(
                "REVIEW_ALREADY_CLAIMED", _("Un autre évaluateur a pris cette séance."), 409
            )
        if not _reviewable(user, membership, now).filter(pk=event.pk).exists():
            raise _forbidden(_("Vous ne pouvez pas évaluer cette séance."))
        EventReview.objects.filter(
            event=event, submitted_at__isnull=True, claimed_at__lte=now - CLAIM_TTL
        ).delete()
        return EventReview.objects.create(event=event, reviewer=user, claimed_at=now)


def _decide(event: Event, status: str, now: datetime) -> None:
    from apps.reports import services as reports

    event.status = status
    event.moderation_reason = ""
    event.moderation_requested_at = None
    if status == Event.Status.VALIDATED:
        event.validated_at = now
    event.save()
    # SEA-10, B12 — validée : ses signalements sont résolus ; rejetée : ils sont libérés.
    reports.settle_for_event(event.pk, now)
    _after_commit("after_event_decided", event.pk)


def submit_review(
    user: User, event_id: UUID, *, is_valid: bool, cleanliness: int, comment: str
) -> Event:
    """RG-SEA-10 — valide : séance validée. Invalide : seconde revue ; deux invalides : rejetée ;
    deux avis contraires : modérateur."""
    _writer(user)
    comment = comment.strip()
    if not is_valid and len(comment) < MIN_COMMENT_LENGTH:
        raise ApiError(
            "VALIDATION_ERROR",
            _("Expliquez pourquoi la séance n’est pas valide."),
            422,
            [{"field": "comment", "code": "required"}],
        )
    now = timezone.now()
    with transaction.atomic():
        event = _locked(event_id)
        review = EventReview.objects.select_for_update().filter(event=event, reviewer=user).first()
        if (
            review is None
            or review.submitted_at is not None
            or review.claimed_at <= now - CLAIM_TTL
            or event.status != Event.Status.DONE
        ):
            raise ApiError(
                "REVIEW_NOT_CLAIMED",
                _("Prenez d’abord cette séance dans la file : votre réservation a pu expirer."),
                409,
            )
        earlier = list(
            event.reviews.filter(submitted_at__isnull=False).values_list("is_valid", flat=True)
        )
        review.is_valid = is_valid
        review.cleanliness_score = cleanliness
        review.comment = comment
        review.submitted_at = now
        review.save()
        audit.record(
            "event.review", "events.EventReview", str(review.pk), actor_id=user.pk,
            after={"event": str(event.pk), "valid": is_valid, "score": cleanliness},
        )  # fmt: skip
        if not earlier:
            if is_valid:
                _decide(event, Event.Status.VALIDATED, now)
            else:
                _after_commit("after_event_closed", event.pk)  # seconde revue demandée
        elif is_valid:
            event.moderation_reason = Event.ModerationReason.DIVERGENT
            event.moderation_requested_at = now
            event.save(update_fields=["moderation_reason", "moderation_requested_at", "updated_at"])
        else:
            _decide(event, Event.Status.REJECTED, now)
    return event


# --- Modération (SEA-09) ----------------------------------------------------------------------


def moderate(
    event_id: UUID, actor: User, *, approve: bool, cleanliness: int | None, comment: str
) -> Event:
    """Le modérateur tranche ; sa décision est inscrite comme une revue, avec sa note."""
    now = timezone.now()
    with transaction.atomic():
        event = _locked(event_id)
        if event.status != Event.Status.DONE or not event.moderation_reason:
            raise _wrong_state(_("Cette séance n’attend pas de modération."))
        reason = event.moderation_reason
        EventReview.objects.update_or_create(
            event=event,
            reviewer=actor,
            defaults={
                "is_valid": approve,
                "cleanliness_score": cleanliness,
                "comment": comment.strip(),
                "submitted_at": now,
            },
        )
        _decide(event, Event.Status.VALIDATED if approve else Event.Status.REJECTED, now)
        audit.record(
            "event.moderate", "events.Event", str(event.pk), actor_id=actor.pk,
            before={"moderation": reason}, after={"status": event.status},
        )  # fmt: skip
    return event


# --- Tâches planifiées (B11) ------------------------------------------------------------------


def advance_statuses(now: datetime | None = None) -> int:
    """Prévue → en cours à l'heure de début."""
    moment = now or timezone.now()
    return Event.objects.filter(status=Event.Status.PLANNED, starts_at__lte=moment).update(
        status=Event.Status.ONGOING, updated_at=moment
    )


def _remind(event: Event, *, tomorrow: bool, now: datetime) -> int:
    participants = event.participants.select_related("user")
    hour = event.starts_at.astimezone(NIAMEY).strftime("%Hh%M")
    quiet = notifications.is_quiet_hour(now)
    for participant in participants:
        if quiet:
            continue
        notifications.queue_sms(
            phone=participant.user.phone,
            locale=participant.user.locale,
            template="event_reminder",
            body=event_reminder_text(
                event.title, hour, event.address, participant.user.locale, tomorrow=tomorrow
            ),
        )
    moment = "demain" if tomorrow else "aujourd’hui"
    return notifications.notify_many(
        (participant.user_id for participant in participants),
        type="EVENT_REMINDER",
        title="Rappel de séance",
        body=f"« {event.title} » {moment} à {hour}. Lieu : {event.address or 'voir la séance'}.",
        data={"screen": "event", "id": str(event.pk)},
    )


def send_reminders(now: datetime | None = None) -> dict[str, int]:
    """SEA-03 — la veille à partir de 18 h, puis 1 h avant ; jamais deux fois le même rappel.
    Entre 21 h et 7 h, le rappel reste dans l'application, sans SMS (A9)."""
    moment = now or timezone.now()
    local = moment.astimezone(NIAMEY)
    counts = {"day_before": 0, "hour_before": 0}
    if local.hour >= 18:
        start = (local + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
        due = Event.objects.filter(
            status=Event.Status.PLANNED,
            reminded_day_before_at__isnull=True,
            starts_at__gte=start,
            starts_at__lt=start + timedelta(days=1),
        )
        for event_id in list(due.values_list("pk", flat=True)):
            with transaction.atomic():
                event = Event.objects.select_for_update().get(pk=event_id)
                if event.reminded_day_before_at is None:
                    _remind(event, tomorrow=True, now=moment)
                    event.reminded_day_before_at = moment
                    event.save(update_fields=["reminded_day_before_at"])
                    counts["day_before"] += 1
    due = Event.objects.filter(
        status=Event.Status.PLANNED,
        reminded_hour_before_at__isnull=True,
        starts_at__gt=moment,
        starts_at__lte=moment + timedelta(hours=1),
    )
    for event_id in list(due.values_list("pk", flat=True)):
        with transaction.atomic():
            event = Event.objects.select_for_update().get(pk=event_id)
            if event.reminded_hour_before_at is None:
                _remind(event, tomorrow=False, now=moment)
                event.reminded_hour_before_at = moment
                event.save(update_fields=["reminded_hour_before_at"])
                counts["hour_before"] += 1
    return counts


def process_reviews(now: datetime | None = None) -> dict[str, int]:
    """B11 — libère les réservations de plus de 24 h ; une séance encore sans décision 72 h
    après la clôture part chez le modérateur (RG-SEA-11)."""
    moment = now or timezone.now()
    released, _details = EventReview.objects.filter(
        submitted_at__isnull=True, claimed_at__lte=moment - CLAIM_TTL
    ).delete()
    moved = (
        Event.objects.filter(
            status=Event.Status.DONE,
            moderation_reason="",
            closed_at__lte=moment - NO_REVIEW_AFTER,
        )
        .annotate(claimed=Exists(_active_claims(moment).filter(event=OuterRef("pk"))))
        .filter(claimed=False)
        .update(
            moderation_reason=Event.ModerationReason.NO_REVIEW,
            moderation_requested_at=moment,
            updated_at=moment,
        )
    )
    return {"released": released, "to_moderation": moved}


# --- Réactions (B12, A9) ----------------------------------------------------------------------


def tell_new_event(event_id: UUID) -> int:
    """A9 « nouvelle séance » : membres et abonnés du quartier, dans l'application."""
    event = Event.objects.select_related("quartier").get(pk=event_id)
    members = Membership.objects.filter(quartier_id=event.quartier_id).values_list(
        "user_id", flat=True
    )
    followers = Follow.objects.filter(quartier_id=event.quartier_id).values_list(
        "user_id", flat=True
    )
    when = event.starts_at.astimezone(NIAMEY).strftime("%d/%m/%Y à %Hh%M")
    recipients = (set(members) | set(followers)) - {event.created_by_id}
    return notifications.notify_many(
        recipients,
        type="EVENT_CREATED",
        title="Nouvelle séance dans votre quartier",
        body=f"« {event.title} », le {when}. Lieu : {event.address or event.quartier.name}.",
        data={"screen": "event", "id": str(event.pk)},
    )


def tell_reviewers(event_id: UUID) -> int:
    """A9 « séance à évaluer » : membres vérifiés depuis 30 jours des autres quartiers."""
    event = Event.objects.select_related("quartier").get(pk=event_id)
    limit = timezone.now() - REVIEWER_SENIORITY
    reviewers = (
        Membership.objects.filter(
            quartier__commune_id=event.quartier.commune_id, verified_at__lte=limit
        )
        .exclude(quartier_id=event.quartier_id)
        .exclude(verified_by=Membership.Verification.NONE)
        .exclude(user_id__in=event.reviews.values("reviewer_id"))
        .values_list("user_id", flat=True)
    )
    return notifications.notify_many(
        reviewers,
        type="EVENT_TO_REVIEW",
        title="Séance à évaluer",
        body=f"« {event.title} » à {event.quartier.name} attend une revue.",
        data={"screen": "reviews"},
    )


def tell_decision(event_id: UUID) -> int:
    """A9 « séance validée / rejetée » : animateurs et participants présents."""
    event = Event.objects.select_related("quartier").get(pk=event_id)
    present = event.participants.filter(checked_in_at__isnull=False).values_list(
        "user_id", flat=True
    )
    animators = Membership.objects.filter(
        quartier_id=event.quartier_id, role=Membership.Role.ANIMATOR
    ).values_list("user_id", flat=True)
    validated = event.status == Event.Status.VALIDATED
    return notifications.notify_many(
        set(present) | set(animators),
        type=f"EVENT_{event.status}",
        title="Séance validée" if validated else "Séance rejetée",
        body=f"« {event.title} » a été {'validée' if validated else 'rejetée'}.",
        data={"screen": "event", "id": str(event.pk)},
    )


# --- Lecture publique (QRT-06) ----------------------------------------------------------------


def base_queryset() -> QuerySet[Event]:
    return (
        Event.objects.filter(quartier__is_active=True)
        .select_related("quartier", "created_by", "project")
        .annotate(
            registered=Count("participants", distinct=True),
            present=Count(
                "participants", filter=Q(participants__checked_in_at__isnull=False), distinct=True
            ),
        )
    )


def by_id(event_id: UUID) -> Event:
    event = base_queryset().filter(pk=event_id).first()
    if event is None:
        raise ApiError("NOT_FOUND", _("Cette séance est introuvable."), 404)
    return event


def of_quartier(quartier_id: UUID, when: str | None) -> QuerySet[Event]:
    events = base_queryset().filter(quartier_id=quartier_id)
    if when == "upcoming":
        return events.filter(status__in=OPEN_STATES).order_by("starts_at", "id")
    if when == "past":
        return events.exclude(status__in=OPEN_STATES).order_by("-starts_at", "id")
    return events.order_by("-starts_at", "id")


def participation(viewer: User | None, event: Event) -> EventParticipant | None:
    if viewer is None:
        return None
    return EventParticipant.objects.filter(event=event, user=viewer).first()


def permissions(viewer: User | None, event: Event) -> Permissions:
    if viewer is None or not viewer.is_active:
        return Permissions()
    now = timezone.now()
    animator = _is_animator(viewer, event)
    host = animator or _is_moderator(viewer)
    status = event.status
    is_open = status in OPEN_STATES
    window = _in_checkin_window(event, now)
    mine = participation(viewer, event)
    registered = getattr(event, "registered", event.participants.count())
    full = event.max_participants is not None and registered >= event.max_participants
    return Permissions(
        can_edit=animator and status == Event.Status.PLANNED,
        can_cancel=animator and status == Event.Status.PLANNED,
        can_show_code=host and is_open and window,
        can_close=host and is_open and now >= event.starts_at,
        can_upload_photos=animator
        and is_open
        and event.starts_at - PHOTOS_OPEN_BEFORE <= now <= event.ends_at + PHOTOS_LATE_AFTER,
        can_register=is_open and mine is None and not full,
        can_unregister=status == Event.Status.PLANNED
        and mine is not None
        and mine.checked_in_at is None,
        can_check_in=is_open and window and (mine is None or mine.checked_in_at is None),
        can_link_reports=animator and is_open,
    )


def my_events(user: User) -> QuerySet[EventParticipant]:
    return (
        EventParticipant.objects.filter(user=user, event__quartier__is_active=True)
        .select_related("event__quartier")
        .order_by("-event__starts_at")[:100]
    )
