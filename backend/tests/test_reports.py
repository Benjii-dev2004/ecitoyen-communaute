"""A8.7 — signalements : création avec photo, confirmations sur place, résolution par une séance
ou par une action, rejet pour abus, doublons, carte et liste."""

from datetime import timedelta
from typing import Any
from unittest.mock import patch
from uuid import uuid4

import pytest
from django.contrib.contenttypes.models import ContentType
from django.contrib.gis.geos import Point
from django.db import transaction
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from apps.core.errors import ApiError
from apps.events import services as events
from apps.events.models import Event
from apps.notifications.models import Notification
from apps.reports import services
from apps.reports.models import Report, ReportConfirmation
from apps.uploads.models import Media
from apps.uploads.storage import MemoryMediaStorage
from apps.users.models import User
from tests.helpers import login_with_totp
from tests.test_donations import bearer, code
from tests.test_events import LAT, LNG, Team, person, photos
from tests.test_media import picture, send

pytestmark = pytest.mark.django_db
JSON = "application/json"
FAR = LAT + 0.01  # environ 1,1 km au nord


@pytest.fixture(autouse=True)
def _immediate(eager_celery: None, monkeypatch: pytest.MonkeyPatch) -> None:
    """Tâches et réactions « après validation » exécutées aussitôt dans le test."""
    monkeypatch.setattr(transaction, "on_commit", lambda func, using=None, robust=False: func())


def moderator() -> User:
    user = person("Modératrice")
    user.platform_role = User.Role.MODERATOR
    user.save(update_fields=["platform_role"])
    return user


def report_of(team: Team, author: User | None = None, *, published: bool = True,
              **fields: Any) -> Report:  # fmt: skip
    defaults: dict[str, Any] = {
        "quartier": team.quartier, "author": author or team.member, "category": "DECHETS",
        "description": "Tas d'ordures près de l'école", "location": Point(LNG, LAT, srid=4326),
        "published_at": timezone.now() if published else None,
    }  # fmt: skip
    return Report.objects.create(**{**defaults, **fields})


def after_photo(report: Report, owner: User) -> Media:
    return Media.objects.create(
        owner=owner, purpose="AFTER", original_key=f"originals/{uuid4()}", mime_type="image/jpeg",
        status=Media.Status.READY, received_at=timezone.now(),
        target_type=ContentType.objects.get_for_model(Report), target_id=report.id,
        public_key=f"media/{uuid4()}.webp", thumb_key=f"media/{uuid4()}-thumb.webp",
    )  # fmt: skip


def new_report(client: Client, user: User | None, key: str | None = None, **body: Any) -> Any:
    headers = bearer(user) if user else {}
    if key:
        headers["Idempotency-Key"] = key
    data = {"category": "DECHETS", "description": "Tas d'ordures", "lat": LAT, "lng": LNG, **body}
    return client.post("/api/v1/reports", data, content_type=JSON, headers=headers)


def confirm(client: Client, user: User, report: Report, lat: float = LAT) -> Any:
    return client.post(
        f"/api/v1/reports/{report.id}/confirmations", {"lat": lat, "lng": LNG},
        content_type=JSON, headers=bearer(user),
    )  # fmt: skip


def resolve(client: Client, user: User, report: Report) -> Any:
    return client.post(f"/api/v1/reports/{report.id}/resolve", headers=bearer(user))


def link(client: Client, user: User, event: Event, *reports: Report) -> Any:
    return client.put(
        f"/api/v1/events/{event.id}/reports", {"reportIds": [str(r.id) for r in reports]},
        content_type=JSON, headers=bearer(user),
    )  # fmt: skip


# Création et publication (SIG-01, RG-SIG-01) -------------------------------------------------


def test_sig_01_report_goes_public_once_its_photo_is_checked(
    client: Client, memory_media_storage: MemoryMediaStorage
) -> None:
    team = Team()
    created = new_report(client, team.member)
    assert created.status_code == 201
    body = created.json()
    assert body["status"] == "OPEN" and body["published"] is False
    assert body["photoStatus"] == "MISSING" and body["permissions"]["canAddPhoto"] is True
    assert body["quartier"]["slug"] == team.quartier.slug
    report = Report.objects.get(pk=body["id"])
    # Pas encore public : invisible des autres, absent de la liste.
    assert client.get(f"/api/v1/reports/{report.id}").status_code == 404
    assert client.get("/api/v1/reports").json()["items"] == []
    assert (
        client.get(f"/api/v1/reports/{report.id}", headers=bearer(team.member)).status_code == 200
    )
    sent = send(client, memory_media_storage, team.member, report, picture(seed=31),
                targetKind="report", purpose="REPORT")  # fmt: skip
    assert sent["status"] == "READY"
    public = client.get(f"/api/v1/reports/{report.id}").json()
    assert public["published"] is True and public["photo"]["thumbUrl"]
    listed = client.get("/api/v1/reports").json()["items"]
    assert [item["id"] for item in listed] == [str(report.id)] and listed[0]["thumbUrl"]
    # Décision du porteur : jamais l'auteur, ni son numéro.
    text = str(public) + str(listed)
    assert team.member.full_name not in text and team.member.phone not in text
    assert "author" not in public


def test_sig_01_rights_and_validation(client: Client) -> None:
    team = Team()
    assert new_report(client, None).status_code == 401
    assert new_report(client, team.member, category="VOLEUR").status_code == 422
    assert new_report(client, team.member, description="x" * 281).status_code == 422
    assert code(new_report(client, team.member, lat=0, lng=0)) == "OUT_OF_AREA"
    team.member.status = User.Status.SUSPENDED
    team.member.save(update_fields=["status"])
    assert code(new_report(client, team.member)) == "ACCOUNT_SUSPENDED"
    # Sans description : accepté (SIG-01 ne l'exige pas).
    assert new_report(client, team.animator, description="").status_code == 201


def test_rg_sig_01_quartier_comes_from_the_place_not_the_author(client: Client) -> None:
    team = Team()
    other = Team("Yantala", commune="Niamey I")
    Report.objects.all().delete()
    other.quartier.center = Point(LNG, LAT + 0.04, srid=4326)
    other.quartier.save(update_fields=["center"])
    body = new_report(client, team.member, lat=LAT + 0.04).json()
    assert body["quartier"]["slug"] == other.quartier.slug


def test_b14_replayed_key_returns_the_same_report(client: Client) -> None:
    team = Team()
    key = str(uuid4())
    first = new_report(client, team.member, key)
    again = new_report(client, team.member, key)
    assert first.status_code == 201 and again.status_code == 200
    assert first.json()["id"] == again.json()["id"] and Report.objects.count() == 1
    assert new_report(client, team.member, "pas-une-cle").status_code == 422


def test_rg_sig_04_ten_reports_a_day_at_most(client: Client) -> None:
    team = Team()
    report_of(team, created_at=timezone.now() - timedelta(days=2))
    for _ in range(10):
        assert new_report(client, team.member).status_code == 201
    refused = new_report(client, team.member)
    assert code(refused) == "RATE_LIMITED" and int(refused.headers["Retry-After"]) > 0
    assert new_report(client, team.animator).status_code == 201


# Photos (B8, B16) ----------------------------------------------------------------------------


def test_b16_who_sends_which_photo(
    client: Client, memory_media_storage: MemoryMediaStorage
) -> None:
    team = Team()
    mine = report_of(team, published=False)
    body = {"purpose": "REPORT", "mimeType": "image/jpeg", "sizeBytes": 1000,
            "targetKind": "report", "targetId": str(mine.id)}  # fmt: skip
    post = lambda user, data: client.post(  # noqa: E731
        "/api/v1/media/uploads", data, content_type=JSON, headers=bearer(user)
    )
    assert post(team.member, body).status_code == 201
    assert post(team.animator, body).status_code == 403
    after = {**body, "purpose": "AFTER"}
    assert post(team.member, after).status_code == 403
    assert code(post(team.animator, after)) == "REPORT_CLOSED"  # pas encore publié
    online = report_of(team)
    assert code(post(team.member, {**body, "targetId": str(online.id)})) == "REPORT_PHOTO_DONE"
    assert post(team.animator, {**after, "targetId": str(online.id)}).status_code == 201
    # Photo déjà utilisée : refusée, l'auteur le voit et peut en renvoyer une.
    used = picture(seed=44)
    send(client, memory_media_storage, team.animator, online, used, targetKind="report",
         purpose="AFTER")  # fmt: skip
    again = send(client, memory_media_storage, team.member, mine, used, targetKind="report",
                 purpose="REPORT")  # fmt: skip
    assert again["status"] == "REJECTED"
    detail = client.get(f"/api/v1/reports/{mine.id}", headers=bearer(team.member)).json()
    assert detail["photoStatus"] == "REJECTED" and "déjà été utilisée" in detail["photoRejection"]
    assert detail["permissions"]["canAddPhoto"] is True and detail["published"] is False


def test_b8_report_photo_taken_far_away_is_flagged() -> None:
    team = Team()
    report = report_of(team, published=False)
    media = Media.objects.create(
        owner=team.member, purpose="REPORT", original_key="originals/r", mime_type="image/jpeg",
        target_type=ContentType.objects.get_for_model(Report), target_id=report.id,
        exif_location=Point(LNG, FAR, srid=4326), status=Media.Status.READY,
    )  # fmt: skip
    services.photo_ready(media)
    report.refresh_from_db()
    assert report.published_at is not None and report.photo_flagged is True
    media.purpose = "AFTER"
    services.photo_ready(media)  # une photo « après » ne publie rien


# Confirmations (SIG-02, RG-SIG-03, CA-SIG-01) ------------------------------------------------


def test_ca_sig_01_third_confirmation_confirms(client: Client) -> None:
    team = Team()
    report = report_of(team)
    assert code(confirm(client, team.member, report)) == "FORBIDDEN"  # son propre signalement
    neighbours = [person(f"Voisin {index}") for index in range(3)]
    assert code(confirm(client, neighbours[0], report, lat=FAR)) == "TOO_FAR"
    assert confirm(client, neighbours[0], report).status_code == 201
    assert confirm(client, neighbours[0], report).status_code == 200  # une seule fois
    second = confirm(client, neighbours[1], report).json()
    assert second["status"] == "OPEN" and second["confirmationsCount"] == 2
    third = confirm(client, neighbours[2], report).json()
    assert third["status"] == "CONFIRMED" and third["confirmationsCount"] == 3
    assert (
        third["permissions"]["hasConfirmed"] is True and third["permissions"]["canConfirm"] is False
    )
    told = Notification.objects.filter(type="REPORT_CONFIRMED").values_list("user_id", flat=True)
    assert set(told) == {team.member.id, *(user.id for user in neighbours)}
    hidden = report_of(team, published=False)
    assert confirm(client, neighbours[0], hidden).status_code == 404
    assert client.post(f"/api/v1/reports/{report.id}/confirmations", {"lat": LAT, "lng": LNG},
                       content_type=JSON).status_code == 401  # fmt: skip


# Résolution par une action (SIG-05, RG-SIG-05, CA-SIG-02) ------------------------------------


def test_ca_sig_02_no_resolution_without_an_after_photo(client: Client) -> None:
    team = Team()
    other = Team("Yantala", commune="Niamey I")
    report = report_of(team)
    ReportConfirmation.objects.create(report=report, user=person())
    assert code(resolve(client, team.member, report)) == "FORBIDDEN"
    assert code(resolve(client, other.animator, report)) == "FORBIDDEN"
    assert code(resolve(client, team.animator, report)) == "AFTER_PHOTO_REQUIRED"
    after_photo(report, team.animator)
    done = resolve(client, team.animator, report).json()
    assert done["status"] == "RESOLVED" and done["resolvedAt"] and len(done["afterPhotos"]) == 1
    told = Notification.objects.filter(type="REPORT_RESOLVED").values_list("user_id", flat=True)
    assert team.member.id in told and len(told) == 2  # auteur et confirmateur
    assert code(resolve(client, team.animator, report)) == "REPORT_CLOSED"
    by_moderator = report_of(team)
    after_photo(by_moderator, team.animator)
    assert resolve(client, moderator(), by_moderator).json()["status"] == "RESOLVED"


# Séances (SEA-10, décision du porteur) -------------------------------------------------------


def test_sea_10_validated_session_resolves_its_reports(client: Client) -> None:
    team = Team()
    first, second = report_of(team), report_of(team, category="CANIVEAU")
    elsewhere = report_of(Team("Yantala", commune="Niamey I"))
    event = team.event(timedelta(hours=3))
    assert code(link(client, team.member, event, first)) == "FORBIDDEN"
    assert code(link(client, team.animator, event, elsewhere)) == "REPORT_NOT_LINKABLE"
    linked = link(client, team.animator, event, first, second)
    assert linked.status_code == 200 and {item["status"] for item in linked.json()} == {
        "IN_PROGRESS"
    }
    shown = client.get(f"/api/v1/events/{event.id}/reports").json()
    assert {item["id"] for item in shown} == {str(first.id), str(second.id)}
    link(client, team.animator, event, first)  # la liste remplace la précédente
    second.refresh_from_db()
    assert second.status == "OPEN" and second.resolved_by_event is None
    Event.objects.filter(pk=event.pk).update(status="DONE", moderation_reason="NO_REVIEW")
    assert code(link(client, team.animator, event, first, second)) == "EVENT_CLOSED"
    photos(event, team.animator)
    events.moderate(event.pk, moderator(), approve=True, cleanliness=4, comment="Propre")
    first.refresh_from_db()
    assert first.status == "RESOLVED" and first.resolved_by_event_id == event.pk
    assert first.resolved_by_id == team.animator.pk and first.resolved_at is not None
    assert Notification.objects.filter(type="REPORT_RESOLVED", user=team.member).exists()


def test_sea_10_rejected_or_cancelled_session_releases_its_reports(client: Client) -> None:
    team = Team()
    confirmed = report_of(team, status="CONFIRMED", confirmations_count=3)
    open_one = report_of(team)
    planned = team.event(timedelta(days=2))
    link(client, team.animator, planned, open_one)
    assert client.post(f"/api/v1/events/{planned.id}/cancel",
                       headers=bearer(team.animator)).status_code == 200  # fmt: skip
    open_one.refresh_from_db()
    assert open_one.status == "OPEN" and open_one.resolved_by_event is None
    ongoing = team.event()
    link(client, team.animator, ongoing, confirmed)
    Event.objects.filter(pk=ongoing.pk).update(status="DONE", moderation_reason="DIVERGENT")
    events.moderate(ongoing.pk, moderator(), approve=False, cleanliness=None, comment="Fausses")
    confirmed.refresh_from_db()
    assert confirmed.status == "CONFIRMED" and confirmed.resolved_by_event is None


# Modération (RG-SIG-02, RG-SIG-06, SIG-03) ---------------------------------------------------


def test_rg_sig_06_three_abuse_rejections_block_30_days_then_reset(client: Client) -> None:
    team = Team()
    judge = moderator()
    start = timezone.now()
    services.reject(report_of(team).pk, judge, kind="PERSON_VISIBLE", reason="Visage visible")
    for _ in range(2):
        services.reject(report_of(team).pk, judge, kind="ABUSE", reason="Insulte")
    assert services.blocked_until(team.member) is None
    services.reject(report_of(team).pk, judge, kind="ABUSE", reason="Insulte")
    until = services.blocked_until(team.member)
    assert until is not None and until > start + timedelta(days=29)
    blocked = new_report(client, team.member)
    assert code(blocked) == "REPORTS_BLOCKED" and blocked.status_code == 403
    later = timezone.now() + timedelta(days=31)
    with patch("django.utils.timezone.now", return_value=later):
        assert services.blocked_until(team.member) is None
        assert new_report(client, team.member).status_code == 201
        # Le compteur est reparti de zéro : un nouveau rejet ne rebloque pas.
        services.reject(report_of(team).pk, judge, kind="ABUSE", reason="Insulte")
        assert services.blocked_until(team.member) is None
    empty = report_of(team)
    assert code_of(lambda: services.reject(empty.pk, judge, kind="ABUSE", reason="")) == (
        "VALIDATION_ERROR"
    )


def test_rg_sig_02_rejected_report_and_its_photos_leave_the_public_space(
    client: Client, memory_media_storage: MemoryMediaStorage
) -> None:
    team = Team()
    report = report_of(team, published=False)
    send(client, memory_media_storage, team.member, report, picture(seed=52),
         targetKind="report", purpose="REPORT")  # fmt: skip
    media = Media.objects.get(target_id=report.id)
    assert media.public_key in memory_media_storage.public
    services.reject(report.pk, moderator(), kind="PERSON_VISIBLE", reason="Visage reconnaissable")
    media.refresh_from_db()
    assert media.public_key == "" and not memory_media_storage.public
    assert client.get(f"/api/v1/reports/{report.id}").status_code == 404
    assert client.get("/api/v1/reports").json()["items"] == []
    mine = client.get(f"/api/v1/reports/{report.id}", headers=bearer(team.member)).json()
    assert mine["status"] == "REJECTED" and mine["rejectionKind"] == "PERSON_VISIBLE"
    assert mine["rejectedReason"] == "Visage reconnaissable" and mine["photo"] is None
    assert code_of(lambda: services.reject(report.pk, moderator(), kind="ABUSE", reason="Encore"))


def code_of(action: Any) -> str:
    try:
        action()
    except ApiError as error:
        return error.code
    return ""


def test_sig_03_duplicate_points_to_the_known_report(client: Client) -> None:
    team = Team()
    original, copy = report_of(team), report_of(team)
    assert code_of(lambda: services.mark_duplicate(copy.pk, moderator(), copy.pk))
    services.mark_duplicate(copy.pk, moderator(), original.pk)
    detail = client.get(f"/api/v1/reports/{copy.id}").json()
    assert detail["status"] == "DUPLICATE" and detail["duplicateOf"] == str(original.id)
    assert [item["id"] for item in client.get("/api/v1/reports").json()["items"]] == [
        str(original.id)
    ]


def test_back_office_reject_action_is_for_moderators(client: Client) -> None:
    team = Team()
    report = report_of(team)
    admin = User.objects.create_superuser(
        "+22790000796", "mot-de-passe-de-test-123", full_name="Admin"
    )
    login_with_totp(client, admin)
    url = reverse("admin:reports_report_changelist")
    selected = {"_selected_action": [str(report.pk)], "action": "reject_reports"}
    form = client.post(url, selected)
    assert form.status_code == 200 and "Type de rejet" in form.content.decode()
    client.post(url, {**selected, "apply": "1", "kind": "ABUSE", "reason": "Propos injurieux"})
    report.refresh_from_db()
    assert report.status == "REJECTED" and report.rejected_by == admin
    page = client.get(reverse("admin:reports_report_change", args=[report.pk]))
    assert page.status_code == 200
    copy, original = report_of(team), report_of(team)
    client.post(url, {"_selected_action": [str(copy.pk)], "action": "mark_duplicates",
                      "apply": "1", "original": str(original.pk)})  # fmt: skip
    copy.refresh_from_db()
    assert copy.status == "DUPLICATE"
    staff = User.objects.create_user(
        "+22790000795", "mot-de-passe-de-test-123", full_name="Staff", is_staff=True
    )
    other = Client()
    login_with_totp(other, staff)
    target = report_of(team)
    other.post(url, {"_selected_action": [str(target.pk)], "action": "reject_reports",
                     "apply": "1", "kind": "ABUSE", "reason": "Essai"})  # fmt: skip
    target.refresh_from_db()
    assert target.status == "OPEN"


# Lecture (SIG-04) ----------------------------------------------------------------------------


def test_sig_04_list_filters_and_pages(client: Client) -> None:
    team = Team()
    north = Team("Yantala", commune="Niamey I")
    waste = report_of(team)
    gutter = report_of(team, category="CANIVEAU", status="CONFIRMED")
    done = report_of(team, status="RESOLVED")
    far = report_of(north, location=Point(LNG, FAR, srid=4326))
    report_of(team, status="REJECTED")
    report_of(team, published=False)

    def ids(**params: Any) -> set[str]:
        return {item["id"] for item in client.get("/api/v1/reports", params).json()["items"]}

    assert ids() == {str(r.id) for r in (waste, gutter, done, far)}
    assert ids(status="OPEN,CONFIRMED") == {str(waste.id), str(gutter.id), str(far.id)}
    assert ids(category="CANIVEAU") == {str(gutter.id)}
    assert ids(quartierId=str(north.quartier.id)) == {str(far.id)}
    box = f"{LNG - 0.001},{LAT - 0.001},{LNG + 0.001},{LAT + 0.001}"
    assert ids(bbox=box) == {str(waste.id), str(gutter.id), str(done.id)}
    first = client.get("/api/v1/reports", {"limit": 3}).json()
    assert len(first["items"]) == 3 and first["nextCursor"] == "3"
    assert (
        client.get("/api/v1/reports", {"bbox": f"{LNG},{LAT},{LNG - 1},{LAT + 1}"}).status_code
        == 422
    )
    assert client.get("/api/v1/reports", {"status": "REJECTED"}).status_code == 422


def test_me_reports_include_those_waiting_for_their_photo(client: Client) -> None:
    team = Team()
    online, waiting = report_of(team), report_of(team, published=False)
    report_of(team, author=team.animator)
    assert client.get("/api/v1/me/reports").status_code == 401
    mine = client.get("/api/v1/me/reports", headers=bearer(team.member)).json()
    assert {(item["id"], item["published"]) for item in mine} == {
        (str(online.id), True), (str(waiting.id), False),
    }  # fmt: skip
