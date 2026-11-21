"""Routes des médias (B10, B16) : adresse d'envoi, confirmation, suivi du traitement."""

from uuid import UUID

from django.http import HttpRequest
from ninja import Router, Status

from apps.core.schemas import ErrorResponse
from apps.uploads import services
from apps.uploads.schemas import MediaOut, UploadIn, UploadOut
from apps.users.auth import bearer, current_user

router = Router(tags=["Médias"])


@router.post(
    "/media/uploads",
    response={201: UploadOut, 401: ErrorResponse, 403: ErrorResponse, 404: ErrorResponse,
              422: ErrorResponse, 429: ErrorResponse},
    by_alias=True,
    auth=bearer,
    operation_id="requestMediaUpload",
)  # fmt: skip
def request_upload(request: HttpRequest, payload: UploadIn) -> Status[UploadOut]:
    """B16 étape 1 — droits vérifiés selon l'entité visée ; envoi direct vers l'espace privé."""
    media, target = services.request_upload(
        current_user(request),
        purpose=payload.purpose,
        mime_type=payload.mime_type,
        size_bytes=payload.size_bytes,
        target_kind=payload.target_kind,
        target_id=payload.target_id,
    )
    return Status(201, UploadOut.of(media, target))


@router.post(
    "/media/{media_id}/confirm",
    response={200: MediaOut, 401: ErrorResponse, 404: ErrorResponse, 409: ErrorResponse},
    by_alias=True,
    auth=bearer,
    operation_id="confirmMediaUpload",
)  # fmt: skip
def confirm(request: HttpRequest, media_id: UUID) -> MediaOut:
    """B16 étape 2 — propriétaire seulement ; l'heure de réception est celle du serveur."""
    return MediaOut.of(services.confirm(current_user(request), media_id))


@router.get(
    "/media/{media_id}",
    response={200: MediaOut, 401: ErrorResponse, 404: ErrorResponse},
    by_alias=True,
    auth=bearer,
    operation_id="getMedia",
)  # fmt: skip
def get_media(request: HttpRequest, media_id: UUID) -> MediaOut:
    """Suivi du traitement par le propriétaire : prêt, ou refusé avec son motif."""
    return MediaOut.of(services.owned(current_user(request), media_id))
