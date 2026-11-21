"""B8 et B16 — envoi des médias, traitement des images, photo réutilisée refusée."""

from datetime import timedelta
from io import BytesIO
from typing import Any
from unittest.mock import Mock
from uuid import uuid4

import pytest
from botocore.exceptions import ClientError
from django.contrib.contenttypes.models import ContentType
from django.contrib.gis.geos import Point
from django.db import transaction
from django.test import Client
from django.utils import timezone
from PIL import Image

from apps.communities.models import Membership
from apps.geo.models import Commune, Quartier
from apps.projects.models import Project
from apps.uploads import processing, services
from apps.uploads.models import Media
from apps.uploads.storage import MemoryMediaStorage, S3MediaStorage, StorageError, public_url
from apps.uploads.tasks import process_media
from apps.users.models import User
from tests.test_donations import bearer, code

pytestmark = pytest.mark.django_db
JSON = "application/json"


@pytest.fixture(autouse=True)
def _tasks_run_here(eager_celery: None, monkeypatch: pytest.MonkeyPatch) -> None:
    """Le traitement des médias s'exécute dans le test, jamais dans la vraie file Redis : les
    tâches lancées « après validation » partent aussitôt."""
    monkeypatch.setattr(transaction, "on_commit", lambda func, using=None, robust=False: func())


def picture(
    seed: int = 1, size: tuple[int, int] = (900, 600), fmt: str = "JPEG", **save: Any
) -> bytes:
    """Image de test : des bandes différentes selon `seed`, donc une empreinte différente."""
    image = Image.new("RGB", size, (240, 240, 240))
    width, height = size
    for index in range(12):
        shade = (seed * 37 + index * 53) % 256
        box = ((index * width) // 12, 0, ((index + 1) * width) // 12, height)
        if (seed >> (index % 6)) & 1:
            box = (0, (index * height) // 12, width, ((index + 1) * height) // 12)
        image.paste((shade, 255 - shade, (shade * 7) % 256), box)
    buffer = BytesIO()
    image.save(buffer, fmt, **save)
    return buffer.getvalue()


def with_metadata() -> bytes:
    exif = Image.Exif()
    exif.get_ifd(processing.EXIF_IFD)[processing.DATE_TIME_ORIGINAL] = "2026:11:20 08:30:00"
    exif.get_ifd(processing.GPS_IFD).update(
        {1: "N", 2: (13.0, 32.0, 6.0), 3: "E", 4: (2.0, 4.0, 30.0)}
    )
    return picture(seed=9, exif=exif.tobytes())


def team_quartier() -> tuple[Quartier, User, User]:
    quartier = Quartier.objects.create(
        commune=Commune.objects.get(name="Niamey III"),
        name="Lazaret",
        slug="lazaret",
        center=Point(2.075, 13.535, srid=4326),
        state=Quartier.State.OPEN,
    )
    animator = User.objects.create_user("+22790000011", full_name="Ibrahim Garba")
    member = User.objects.create_user("+22790000012", full_name="Awa Issa")
    Membership.objects.create(user=animator, quartier=quartier, role=Membership.Role.ANIMATOR)
    Membership.objects.create(user=member, quartier=quartier)
    return quartier, animator, member


def draft(quartier: Quartier, author: User) -> Project:
    return Project.objects.create(
        quartier=quartier, title="Poubelles", slug=f"poubelles-{uuid4().hex[:6]}",
        category="SALUBRITE", goal_amount=10_000, created_by=author,
    )  # fmt: skip


def ask(client: Client, user: User, project: Project, **body: Any) -> Any:
    payload = {
        "purpose": "BEFORE",
        "mimeType": "image/jpeg",
        "sizeBytes": 50_000,
        "targetKind": "project",
        "targetId": str(project.id),
        **body,
    }
    return client.post("/api/v1/media/uploads", payload, content_type=JSON, headers=bearer(user))


def send(client: Client, storage: MemoryMediaStorage, user: User, project: Project,
         data: bytes, **body: Any) -> dict[str, Any]:  # fmt: skip
    """Demande, envoi direct (simulé) puis confirmation ; le worker traite aussitôt."""
    created = ask(client, user, project, **body)
    assert created.status_code == 201, created.json()
    media_id = created.json()["media"]["id"]
    storage.put_private(created.json()["upload"]["fields"]["key"], data)
    confirmed = client.post(f"/api/v1/media/{media_id}/confirm", headers=bearer(user))
    assert confirmed.status_code == 200
    result: dict[str, Any] = client.get(f"/api/v1/media/{media_id}", headers=bearer(user)).json()
    return result


def test_b16_upload_address_requires_the_right_role(client: Client) -> None:
    quartier, animator, member = team_quartier()
    project = draft(quartier, animator)
    response = ask(client, animator, project)
    assert response.status_code == 201
    body = response.json()
    assert body["media"]["status"] == "PENDING_UPLOAD"
    assert body["upload"]["fields"]["key"] == f"originals/{body['media']['id']}"
    assert body["maxBytes"] == services.MAX_IMAGE_BYTES and body["expiresIn"] == 900
    # Interdit : simple membre, visiteur, mauvaise finalité ou mauvais format, cible inconnue.
    assert ask(client, member, project).status_code == 403
    anonymous = client.post("/api/v1/media/uploads", {}, content_type=JSON)
    assert anonymous.status_code == 401
    assert code(ask(client, animator, project, purpose="AVATAR")) == "VALIDATION_ERROR"
    assert code(ask(client, animator, project, mimeType="application/pdf")) == "VALIDATION_ERROR"
    assert code(ask(client, animator, project, sizeBytes=20 * 1024 * 1024)) == "VALIDATION_ERROR"
    assert ask(client, animator, project, targetId=str(uuid4())).status_code == 404
    project.status = Project.Status.COMPLETED
    project.save()
    assert code(ask(client, animator, project)) == "PROJECT_WRONG_STATE"


def test_b16_image_processed_metadata_read_then_removed(
    client: Client, memory_media_storage: MemoryMediaStorage
) -> None:
    quartier, animator, member = team_quartier()
    project = draft(quartier, animator)
    created = ask(client, animator, project)
    media_id = created.json()["media"]["id"]
    # Confirmer avant l'arrivée du fichier : refusé ; un autre utilisateur ne voit rien.
    early = client.post(f"/api/v1/media/{media_id}/confirm", headers=bearer(animator))
    assert code(early) == "MEDIA_NOT_UPLOADED"
    assert (
        client.post(f"/api/v1/media/{media_id}/confirm", headers=bearer(member)).status_code == 404
    )
    assert client.get(f"/api/v1/media/{media_id}", headers=bearer(member)).status_code == 404
    memory_media_storage.put_private(f"originals/{media_id}", with_metadata())
    before = timezone.now()
    confirmed = client.post(f"/api/v1/media/{media_id}/confirm", headers=bearer(animator))
    assert confirmed.status_code == 200
    media = Media.objects.get(pk=media_id)
    assert media.status == Media.Status.READY
    assert media.received_at is not None and media.received_at >= before  # heure serveur (B8)
    assert media.taken_at is not None and media.taken_at.isoformat() == "2026-11-20T07:30:00+00:00"
    assert media.exif_location is not None
    assert round(media.exif_location.y, 3) == 13.535 and round(media.exif_location.x, 3) == 2.075
    assert len(media.phash) == 16 and (media.width, media.height) == (900, 600)
    published, mime = memory_media_storage.public[media.public_key]
    assert mime == "image/webp"
    with Image.open(BytesIO(published)) as image:
        assert image.format == "WEBP" and not image.getexif()  # aucune métadonnée publiée
    with Image.open(BytesIO(memory_media_storage.public[media.thumb_key][0])) as thumb:
        assert max(thumb.size) == 320
    body = client.get(f"/api/v1/media/{media_id}", headers=bearer(animator)).json()
    assert body["url"] == public_url(media.public_key) and body["thumbUrl"].endswith("-thumb.webp")
    # Une seconde confirmation ne relance rien.
    again = client.post(f"/api/v1/media/{media_id}/confirm", headers=bearer(animator))
    assert again.json()["status"] == "READY"
    assert process_media.run(media_id) == "skipped"


def test_b8_reused_photo_is_rejected(
    client: Client, memory_media_storage: MemoryMediaStorage
) -> None:
    quartier, animator, _member = team_quartier()
    project = draft(quartier, animator)
    first = send(client, memory_media_storage, animator, project, picture(seed=3))
    assert first["status"] == "READY"
    # La même photo, réduite et réenregistrée, sur une autre finalité de preuve : refusée.
    smaller = picture(seed=3, size=(600, 400), quality=70)
    again = send(client, memory_media_storage, animator, project, smaller, purpose="AFTER")
    assert again["status"] == "REJECTED"
    assert again["rejectionCode"] == "PHOTO_ALREADY_USED"
    assert "déjà été utilisée" in again["rejectionMessage"]
    # Une autre photo passe ; une couverture peut resservir.
    assert (
        send(client, memory_media_storage, animator, project, picture(seed=40))["status"] == "READY"
    )
    cover = send(client, memory_media_storage, animator, project, picture(seed=3), purpose="COVER")
    assert cover["status"] == "READY"


def test_b16_wrong_or_broken_files_are_rejected(
    client: Client, memory_media_storage: MemoryMediaStorage
) -> None:
    quartier, animator, _member = team_quartier()
    project = draft(quartier, animator)
    png_as_jpeg = send(client, memory_media_storage, animator, project, picture(seed=5, fmt="PNG"))
    assert png_as_jpeg["rejectionCode"] == "FILE_INVALID"
    broken = send(client, memory_media_storage, animator, project, b"pas une image")
    assert broken["rejectionCode"] == "FILE_INVALID"
    transparent = Image.new("RGBA", (40, 40), (0, 0, 0, 0))
    buffer = BytesIO()
    transparent.save(buffer, "PNG")
    png = send(
        client, memory_media_storage, animator, project, buffer.getvalue(), mimeType="image/png"
    )
    assert png["status"] == "READY"


def processing_media(owner: User, purpose: str = "QUOTE", mime: str = "application/pdf") -> Media:
    return Media.objects.create(
        owner=owner, purpose=purpose, original_key=f"originals/{uuid4()}", mime_type=mime,
        status=Media.Status.PROCESSING, received_at=timezone.now(),
    )  # fmt: skip


def test_b16_documents_size_and_missing_files(
    memory_media_storage: MemoryMediaStorage, monkeypatch: pytest.MonkeyPatch
) -> None:
    owner = User.objects.create_user("+22790000013", full_name="Trésorière")
    pdf = processing_media(owner)
    memory_media_storage.put_private(pdf.original_key, b"%PDF-1.7 devis")
    assert services.process(pdf.id).status == Media.Status.READY  # type: ignore[union-attr]
    assert memory_media_storage.public[f"media/{pdf.id}.pdf"][1] == "application/pdf"
    fake = processing_media(owner)
    memory_media_storage.put_private(fake.original_key, b"<html>")
    assert services.process(fake.id).rejection_reason == "FILE_INVALID"  # type: ignore[union-attr]
    missing = processing_media(owner, "BEFORE", "image/jpeg")
    assert services.process(missing.id).rejection_reason == "FILE_MISSING"  # type: ignore[union-attr]
    monkeypatch.setattr(services, "MAX_IMAGE_BYTES", 10)
    heavy = processing_media(owner, "BEFORE", "image/jpeg")
    memory_media_storage.put_private(heavy.original_key, picture(seed=2))
    assert services.process(heavy.id).rejection_reason == "FILE_TOO_LARGE"  # type: ignore[union-attr]
    assert services.process(uuid4()) is None


def test_b11_cleanup_removes_unconfirmed_and_old_rejected_media(
    memory_media_storage: MemoryMediaStorage,
) -> None:
    owner = User.objects.create_user("+22790000014", full_name="Animatrice")
    old = timezone.now() - timedelta(days=31)
    stale = Media.objects.create(
        owner=owner, purpose="BEFORE", original_key="originals/a", mime_type="image/jpeg",
        created_at=old,
    )  # fmt: skip
    rejected = Media.objects.create(
        owner=owner, purpose="BEFORE", original_key="originals/b", mime_type="image/jpeg",
        status=Media.Status.REJECTED, created_at=old,
    )  # fmt: skip
    kept = Media.objects.create(
        owner=owner, purpose="BEFORE", original_key="originals/c", mime_type="image/jpeg",
        status=Media.Status.READY, created_at=old,
    )  # fmt: skip
    recent = Media.objects.create(
        owner=owner, purpose="BEFORE", original_key="originals/d", mime_type="image/jpeg"
    )
    memory_media_storage.put_private("originals/a", b"x")
    assert services.cleanup() == {"pending": 1, "rejected": 1}
    assert set(Media.objects.values_list("pk", flat=True)) == {kept.pk, recent.pk}
    assert "originals/a" not in memory_media_storage.private
    assert not Media.objects.filter(pk__in=[stale.pk, rejected.pk]).exists()


def test_b13_upload_requests_are_rate_limited(client: Client) -> None:
    quartier, animator, _member = team_quartier()
    project = draft(quartier, animator)
    for _ in range(services.UPLOADS_PER_HOUR):
        assert ask(client, animator, project).status_code == 201
    limited = ask(client, animator, project)
    assert limited.status_code == 429 and limited["Retry-After"]


def test_b16_exif_edge_cases() -> None:
    assert processing._taken_at(Image.Exif()) is None
    broken = Image.Exif()
    broken[processing.DATE_TIME] = "pas une date"
    assert processing._taken_at(broken) is None
    assert processing._location(Image.Exif()) is None
    null_island = Image.Exif()
    null_island.get_ifd(processing.GPS_IFD).update({1: "N", 2: (0, 0, 0), 3: "E", 4: (0, 0, 0)})
    assert processing._location(null_island) is None
    south_west = Image.Exif()
    south_west.get_ifd(processing.GPS_IFD).update({1: "S", 2: (1, 0, 0), 3: "W", 4: (2, 0, 0)})
    assert processing._location(south_west) == (-1.0, -2.0)


def test_b16_s3_storage_adapter() -> None:
    client = Mock()
    client.generate_presigned_post.return_value = {
        "url": "http://minio/private",
        "fields": {"key": "k"},
    }
    client.head_object.side_effect = [
        {"ContentLength": 12},
        ClientError({"Error": {}}, "HeadObject"),
    ]
    client.get_object.side_effect = [
        {"Body": Mock(read=Mock(return_value=b"data"))},
        ClientError({"Error": {}}, "GetObject"),
    ]
    storage = S3MediaStorage(client)
    target = storage.upload_target("originals/x", "image/jpeg", 100, 900)
    assert target.url == "http://minio/private" and target.fields == {"key": "k"}
    conditions = client.generate_presigned_post.call_args.kwargs["Conditions"]
    assert ["content-length-range", 1, 100] in conditions
    assert storage.size_of("originals/x") == 12 and storage.size_of("originals/y") is None
    assert storage.read_private("originals/x") == b"data"
    with pytest.raises(StorageError):
        storage.read_private("originals/y")
    storage.write_public("media/x.webp", b"w", "image/webp")
    storage.delete_private("originals/x")
    storage.delete_public("media/x.webp")
    assert client.put_object.call_args.kwargs["ContentType"] == "image/webp"
    assert client.delete_object.call_count == 2
    assert public_url("") is None


def test_b16_targets_attached_to_their_entity(client: Client) -> None:
    quartier, animator, _member = team_quartier()
    project = draft(quartier, animator)
    media = Media.objects.get(pk=ask(client, animator, project).json()["media"]["id"])
    assert media.target_type == ContentType.objects.get_for_model(Project)
    assert media.target_id == project.id and media.owner == animator
