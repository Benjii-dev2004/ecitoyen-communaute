"""B16 — stockage des médias derrière une interface : S3 (MinIO en local, fournisseur S3 en
production) ou mémoire (tests). Les originaux restent dans l'espace privé ; seules les versions
traitées sont écrites dans l'espace public."""

from dataclasses import dataclass, field
from functools import lru_cache
from typing import Any, Protocol

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError
from django.conf import settings


@dataclass(frozen=True)
class UploadTarget:
    """Formulaire d'envoi direct vers l'espace privé (POST multipart, champs à recopier)."""

    url: str
    fields: dict[str, str]


class StorageError(Exception):
    pass


class MediaStorage(Protocol):
    def upload_target(
        self, key: str, mime_type: str, max_bytes: int, expires_in: int
    ) -> UploadTarget: ...

    def size_of(self, key: str) -> int | None: ...

    def read_private(self, key: str) -> bytes: ...

    def write_public(self, key: str, data: bytes, mime_type: str) -> None: ...

    def delete_private(self, key: str) -> None: ...

    def delete_public(self, key: str) -> None: ...


class S3MediaStorage:
    """Adresse d'envoi signée : type exact et taille plafonnée, imposés par le stockage."""

    def __init__(self, client: Any) -> None:
        self.client = client

    def upload_target(
        self, key: str, mime_type: str, max_bytes: int, expires_in: int
    ) -> UploadTarget:
        post = self.client.generate_presigned_post(
            Bucket=settings.S3_PRIVATE_BUCKET,
            Key=key,
            Fields={"Content-Type": mime_type},
            Conditions=[{"Content-Type": mime_type}, ["content-length-range", 1, max_bytes]],
            ExpiresIn=expires_in,
        )
        return UploadTarget(url=post["url"], fields=dict(post["fields"]))

    def size_of(self, key: str) -> int | None:
        try:
            head = self.client.head_object(Bucket=settings.S3_PRIVATE_BUCKET, Key=key)
        except ClientError:
            return None
        return int(head["ContentLength"])

    def read_private(self, key: str) -> bytes:
        try:
            body = self.client.get_object(Bucket=settings.S3_PRIVATE_BUCKET, Key=key)["Body"]
            return bytes(body.read())
        except ClientError as error:
            raise StorageError("read") from error

    def write_public(self, key: str, data: bytes, mime_type: str) -> None:
        self.client.put_object(
            Bucket=settings.S3_PUBLIC_BUCKET,
            Key=key,
            Body=data,
            ContentType=mime_type,
            CacheControl="public, max-age=31536000, immutable",
        )

    def delete_private(self, key: str) -> None:
        self.client.delete_object(Bucket=settings.S3_PRIVATE_BUCKET, Key=key)

    def delete_public(self, key: str) -> None:
        self.client.delete_object(Bucket=settings.S3_PUBLIC_BUCKET, Key=key)


@dataclass
class MemoryMediaStorage:
    """Stockage en mémoire pour les tests : `put_private` remplace l'envoi par l'application."""

    private: dict[str, bytes] = field(default_factory=dict)
    public: dict[str, tuple[bytes, str]] = field(default_factory=dict)

    def upload_target(
        self, key: str, mime_type: str, max_bytes: int, expires_in: int
    ) -> UploadTarget:
        return UploadTarget(url="memory://private", fields={"key": key, "Content-Type": mime_type})

    def put_private(self, key: str, data: bytes) -> None:
        self.private[key] = data

    def size_of(self, key: str) -> int | None:
        data = self.private.get(key)
        return None if data is None else len(data)

    def read_private(self, key: str) -> bytes:
        try:
            return self.private[key]
        except KeyError as error:
            raise StorageError("read") from error

    def write_public(self, key: str, data: bytes, mime_type: str) -> None:
        self.public[key] = (data, mime_type)

    def delete_private(self, key: str) -> None:
        self.private.pop(key, None)

    def delete_public(self, key: str) -> None:
        self.public.pop(key, None)

    def clear(self) -> None:
        self.private.clear()
        self.public.clear()


MEMORY_STORAGE = MemoryMediaStorage()


@lru_cache(maxsize=1)
def _s3_client() -> Any:
    return boto3.client(
        "s3",
        endpoint_url=settings.S3_ENDPOINT,
        aws_access_key_id=settings.S3_ACCESS_KEY,
        aws_secret_access_key=settings.S3_SECRET_KEY,
        region_name="us-east-1",
        config=Config(signature_version="s3v4", s3={"addressing_style": "path"}),
    )


def get_storage() -> MediaStorage:
    if settings.MEDIA_STORAGE == "memory":
        return MEMORY_STORAGE
    return S3MediaStorage(_s3_client())  # pragma: no cover - service réel, vérifié en essai


def public_url(key: str) -> str | None:
    if not key:
        return None
    return f"{settings.MEDIA_PUBLIC_BASE_URL.rstrip('/')}/{key}"
