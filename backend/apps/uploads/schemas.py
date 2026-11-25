from typing import Literal
from uuid import UUID

from pydantic import Field

from apps.core.schemas import ApiSchema
from apps.uploads import services
from apps.uploads.models import Media
from apps.uploads.storage import UploadTarget, public_url

MediaPurpose = Literal["AVATAR", "COVER", "BEFORE", "AFTER", "RECEIPT", "QUOTE", "REPORT", "PROOF",
                       "LOGO"]  # fmt: skip
MediaMimeType = Literal["image/jpeg", "image/png", "image/webp", "application/pdf"]
MediaStatus = Literal["PENDING_UPLOAD", "PROCESSING", "READY", "REJECTED"]


class UploadIn(ApiSchema):
    purpose: MediaPurpose
    mime_type: MediaMimeType
    size_bytes: int = Field(gt=0, le=100 * 1024 * 1024)
    target_kind: Literal["project", "event", "report"] = Field(description="Type d'entité visée.")
    target_id: UUID


class UploadFormOut(ApiSchema):
    url: str
    fields: dict[str, str] = Field(description="Champs à recopier dans l'envoi (POST multipart).")


class MediaOut(ApiSchema):
    id: UUID
    purpose: MediaPurpose
    status: MediaStatus
    url: str | None
    thumb_url: str | None
    width: int | None
    height: int | None
    rejection_code: str | None
    rejection_message: str | None

    @classmethod
    def of(cls, media: Media) -> "MediaOut":
        rejected = media.status == Media.Status.REJECTED
        return cls(
            id=media.id,
            purpose=media.purpose,  # type: ignore[arg-type]
            status=media.status,  # type: ignore[arg-type]
            url=public_url(media.public_key),
            thumb_url=public_url(media.thumb_key),
            width=media.width,
            height=media.height,
            rejection_code=media.rejection_reason if rejected else None,
            rejection_message=services.rejection_message(media.rejection_reason)
            if rejected
            else None,
        )


class UploadOut(ApiSchema):
    media: MediaOut
    upload: UploadFormOut
    max_bytes: int
    expires_in: int

    @classmethod
    def of(cls, media: Media, target: UploadTarget) -> "UploadOut":
        return cls(
            media=MediaOut.of(media),
            upload=UploadFormOut(url=target.url, fields=target.fields),
            max_bytes=services.MAX_PDF_BYTES
            if media.mime_type == Media.MimeType.PDF
            else services.MAX_IMAGE_BYTES,
            expires_in=services.UPLOAD_EXPIRES_SECONDS,
        )
