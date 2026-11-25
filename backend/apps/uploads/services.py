"""B16 — envoi des médias : adresse d'envoi après contrôle des droits, confirmation, traitement
par le worker et refus d'une photo déjà utilisée sur la plateforme (B8)."""

import logging
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

from django.contrib.contenttypes.models import ContentType
from django.contrib.gis.geos import Point
from django.db import connection, models, transaction
from django.utils import timezone
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy

from apps.core.errors import ApiError
from apps.core.ratelimit import hit
from apps.uploads import processing
from apps.uploads.models import Media
from apps.uploads.storage import UploadTarget, get_storage
from apps.users.models import User

logger = logging.getLogger(__name__)

MAX_IMAGE_BYTES = 10 * 1024 * 1024
MAX_PDF_BYTES = 10 * 1024 * 1024
UPLOAD_EXPIRES_SECONDS = 15 * 60
UPLOADS_PER_HOUR = 30
# B8 — distance de Hamming maximale entre deux empreintes pour « photo déjà utilisée ».
REUSE_DISTANCE = 6
# Photos qui prouvent quelque chose : une photo déjà vue ailleurs sur la plateforme est refusée.
# Couverture, avatar et logo peuvent légitimement resservir.
PROOF_PURPOSES = (
    Media.Purpose.BEFORE,
    Media.Purpose.AFTER,
    Media.Purpose.RECEIPT,
    Media.Purpose.QUOTE,
    Media.Purpose.REPORT,
    Media.Purpose.PROOF,
)
IMAGE_TYPES = (Media.MimeType.JPEG, Media.MimeType.PNG, Media.MimeType.WEBP)
DOCUMENT_PURPOSES = (Media.Purpose.RECEIPT, Media.Purpose.QUOTE)
NEVER_CONFIRMED_AFTER = timedelta(hours=24)
REJECTED_KEPT_FOR = timedelta(days=30)
REUSE_LOCK_KEY = (
    7_420_019  # verrou consultatif : deux photos semblables traitées l'une après l'autre
)

REJECTIONS = {
    "PHOTO_ALREADY_USED": gettext_lazy(
        "Cette photo a déjà été utilisée sur la plateforme. Prenez une nouvelle photo."
    ),
    "FILE_INVALID": gettext_lazy("Ce fichier n’est pas une image ou un document valide."),
    "FILE_TOO_LARGE": gettext_lazy("Ce fichier est trop lourd (10 Mo au maximum)."),
    "FILE_MISSING": gettext_lazy("Le fichier n’est pas arrivé. Envoyez-le de nouveau."),
}


@dataclass(frozen=True)
class TargetRule:
    """Ce qu'on peut joindre à une entité, et qui le peut (B16 étape 1)."""

    model: type[models.Model]
    purposes: tuple[str, ...]
    authorize: Callable[[User, Any, str], None]
    # Réaction quand une photo devient « prête » (ex. position loin du lieu d'une séance, B8).
    on_ready: Callable[[Media], None] | None = None


TARGETS: dict[str, TargetRule] = {}


def register_target(kind: str, rule: TargetRule) -> None:
    """Chaque module déclare ses cibles au démarrage (projets à l'étape 7, puis séances…)."""
    TARGETS[kind] = rule


def rejection_message(code: str) -> str:
    return str(REJECTIONS.get(code, REJECTIONS["FILE_INVALID"]))


def _max_bytes(mime_type: str) -> int:
    return MAX_PDF_BYTES if mime_type == Media.MimeType.PDF else MAX_IMAGE_BYTES


def _not_found() -> ApiError:
    return ApiError("NOT_FOUND", _("Ce média est introuvable."), 404)


def request_upload(
    user: User,
    *,
    purpose: str,
    mime_type: str,
    size_bytes: int,
    target_kind: str,
    target_id: UUID,
) -> tuple[Media, UploadTarget]:
    """Crée le média « en attente d'envoi » et renvoie l'adresse d'envoi direct (15 min)."""
    from apps.users.services import ensure_can_write

    ensure_can_write(user)
    rule = TARGETS.get(target_kind)
    if rule is None or purpose not in rule.purposes:
        raise ApiError(
            "VALIDATION_ERROR",
            _("Ce type de fichier ne peut pas être joint ici."),
            422,
            [{"field": "purpose", "code": "invalid"}],
        )
    allowed = (*IMAGE_TYPES, Media.MimeType.PDF) if purpose in DOCUMENT_PURPOSES else IMAGE_TYPES
    if mime_type not in allowed:
        raise ApiError(
            "VALIDATION_ERROR",
            _("Formats acceptés : JPEG, PNG ou WebP (et PDF pour un devis ou une facture)."),
            422,
            [{"field": "mimeType", "code": "invalid"}],
        )
    if size_bytes > _max_bytes(mime_type):
        raise ApiError(
            "VALIDATION_ERROR",
            str(REJECTIONS["FILE_TOO_LARGE"]),
            422,
            [{"field": "sizeBytes", "code": "too_large"}],
        )
    target = rule.model._default_manager.filter(pk=target_id).first()
    if target is None:
        raise ApiError("NOT_FOUND", _("L’élément visé est introuvable."), 404)
    rule.authorize(user, target, purpose)
    limited = hit("media-upload", str(user.pk), UPLOADS_PER_HOUR, 3600)
    if not limited.allowed:
        raise ApiError(
            "RATE_LIMITED",
            _("Trop d’envois en peu de temps. Réessayez dans une heure."),
            429,
            headers={"Retry-After": str(limited.retry_after)},
        )
    media_id = uuid4()
    media = Media.objects.create(
        id=media_id,
        owner=user,
        purpose=purpose,
        target_type=ContentType.objects.get_for_model(rule.model),
        target_id=target_id,
        original_key=f"originals/{media_id}",
        mime_type=mime_type,
        size_bytes=size_bytes,
    )
    upload = get_storage().upload_target(
        media.original_key, mime_type, _max_bytes(mime_type), UPLOAD_EXPIRES_SECONDS
    )
    return media, upload


def owned(user: User, media_id: UUID) -> Media:
    media = Media.objects.filter(pk=media_id, owner=user).first()
    if media is None:
        raise _not_found()
    return media


def confirm(user: User, media_id: UUID) -> Media:
    """B16 étape 2 — le fichier est arrivé : heure de réception serveur (B8), puis traitement."""
    with transaction.atomic():
        media = Media.objects.select_for_update().filter(pk=media_id, owner=user).first()
        if media is None:
            raise _not_found()
        if media.status != Media.Status.PENDING_UPLOAD:
            return media
        size = get_storage().size_of(media.original_key)
        if size is None:
            raise ApiError("MEDIA_NOT_UPLOADED", str(REJECTIONS["FILE_MISSING"]), 409)
        media.status = Media.Status.PROCESSING
        media.size_bytes = size
        media.received_at = timezone.now()
        media.save(update_fields=["status", "size_bytes", "received_at"])

        def dispatch() -> None:
            from apps.uploads.tasks import process_media

            process_media.delay(str(media.pk))

        transaction.on_commit(dispatch)
    return media


def _reject(media: Media, code: str) -> Media:
    media.status = Media.Status.REJECTED
    media.rejection_reason = code
    media.save(update_fields=["status", "rejection_reason"])
    logger.info("media.rejected", extra={"code": code})
    return media


def find_reused(phash: str, exclude_id: UUID) -> UUID | None:
    """Photo « prête » déjà sur la plateforme à moins de 6 bits d'écart (B8)."""
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT id FROM uploads_media
            WHERE status = %s AND phash <> '' AND purpose = ANY(%s) AND id <> %s
              AND bit_count(('x' || phash)::bit(64) # ('x' || %s)::bit(64)) <= %s
            LIMIT 1
            """,
            [
                Media.Status.READY,
                [str(purpose) for purpose in PROOF_PURPOSES],
                exclude_id,
                phash,
                REUSE_DISTANCE,
            ],
        )
        row = cursor.fetchone()
    return row[0] if row else None


def process(media_id: UUID) -> Media | None:
    """B16 étape 3 — exécuté par le worker ; relancer sur un média traité ne fait rien."""
    media = Media.objects.filter(pk=media_id, status=Media.Status.PROCESSING).first()
    if media is None:
        return None
    storage = get_storage()
    try:
        raw = storage.read_private(media.original_key)
    except Exception:  # noqa: BLE001 - fichier effacé ou stockage indisponible
        return _reject(media, "FILE_MISSING")
    if len(raw) > _max_bytes(media.mime_type):
        return _reject(media, "FILE_TOO_LARGE")
    try:
        if media.mime_type == Media.MimeType.PDF:
            processing.check_pdf(raw)
            public_key = f"media/{media.pk}.pdf"
            storage.write_public(public_key, raw, Media.MimeType.PDF)
            media.public_key = public_key
            media.status = Media.Status.READY
            media.save(update_fields=["public_key", "status"])
            return media
        image = processing.process_image(raw, media.mime_type)
    except processing.MediaRejected as rejected:
        return _reject(media, rejected.code)
    with transaction.atomic():
        with connection.cursor() as cursor:
            cursor.execute("SELECT pg_advisory_xact_lock(%s)", [REUSE_LOCK_KEY])
        locked = Media.objects.select_for_update().filter(pk=media.pk).first()
        if locked is None or locked.status != Media.Status.PROCESSING:
            return locked  # déjà traité par une autre exécution de la tâche
        media = locked
        if media.purpose in PROOF_PURPOSES and find_reused(image.phash, media.pk):
            media.phash = image.phash
            media.save(update_fields=["phash"])
            return _reject(media, "PHOTO_ALREADY_USED")
        media.public_key = f"media/{media.pk}.webp"
        media.thumb_key = f"media/{media.pk}-thumb.webp"
        storage.write_public(media.public_key, image.data, Media.MimeType.WEBP)
        storage.write_public(media.thumb_key, image.thumb, Media.MimeType.WEBP)
        media.width, media.height, media.phash = image.width, image.height, image.phash
        media.taken_at = image.taken_at
        if image.location is not None:
            media.exif_location = Point(image.location[1], image.location[0], srid=4326)
        media.status = Media.Status.READY
        media.save()
        _after_ready(media)
    return media


def _after_ready(media: Media) -> None:
    if media.target_type is None:
        return
    model = media.target_type.model_class()
    for rule in TARGETS.values():
        if rule.model is model and rule.on_ready is not None:
            rule.on_ready(media)


def ready_for(target: models.Model, purpose: str) -> models.QuerySet[Media]:
    """Médias prêts joints à une entité, du plus ancien au plus récent."""
    return Media.objects.filter(
        target_type=ContentType.objects.get_for_model(type(target)),
        target_id=target.pk,
        purpose=purpose,
        status=Media.Status.READY,
    ).order_by("received_at", "created_at")


def attached_to(target: models.Model) -> models.QuerySet[Media]:
    """Tous les médias joints à une entité, quel que soit leur état."""
    return Media.objects.filter(
        target_type=ContentType.objects.get_for_model(type(target)), target_id=target.pk
    )


def unpublish(media: Media) -> None:
    """Retire les versions publiques (contenu rejeté par la modération). L'original reste privé
    pour la modération, et l'empreinte reste connue : la même photo ne peut pas resservir (B8)."""
    storage = get_storage()
    for key in (media.public_key, media.thumb_key):
        if key:
            try:
                storage.delete_public(key)
            except Exception:  # noqa: BLE001 - déjà absent : rien à faire
                logger.info("media.unpublish_missing")
    if media.public_key or media.thumb_key:
        media.public_key = ""
        media.thumb_key = ""
        media.save(update_fields=["public_key", "thumb_key"])


def cleanup(now: datetime | None = None) -> dict[str, int]:
    """B11 et B16 — médias jamais confirmés (24 h) et médias refusés (30 jours) : fichiers et
    fiches supprimés. Aucun n'a jamais été « prêt », donc aucun n'est lié à de l'argent."""
    now = now or timezone.now()
    storage = get_storage()
    stale = Media.objects.filter(
        models.Q(status=Media.Status.PENDING_UPLOAD, created_at__lt=now - NEVER_CONFIRMED_AFTER)
        | models.Q(status=Media.Status.REJECTED, created_at__lt=now - REJECTED_KEPT_FOR)
    )
    counts = {"pending": 0, "rejected": 0}
    for media in stale:
        try:
            storage.delete_private(media.original_key)
        except Exception:  # noqa: BLE001 - déjà absent : rien à faire
            logger.warning("media.cleanup.delete_failed")
        counts["pending" if media.status == Media.Status.PENDING_UPLOAD else "rejected"] += 1
        media.delete()
    return counts
