"""A8.6 et B8 — séances : création, QR rotatif, présence, photos, clôture, revues et modération."""

from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime, timedelta
from typing import Any
from unittest.mock import patch
from uuid import uuid4
from zoneinfo import ZoneInfo

import pytest
from django.contrib.contenttypes.models import ContentType
from django.contrib.gis.geos import Point
from django.db import transaction
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from apps.audit.models import AuditLog
from apps.communities.models import Follow, Membership
from apps.core.errors import ApiError
from apps.events import services
from apps.events.models import Event, EventParticipant, EventReview
from apps.events.tasks import (
    process_review_queue,
    send_event_reminders,
    update_event_statuses,
)
from apps.geo.models import Commune, Quartier
from apps.notifications.models import Notification, SmsMessage
from apps.parameters.models import Setting
from apps.uploads.models import Media
from apps.uploads.storage import MemoryMediaStorage
from apps.users.models import User
from tests.helpers import login_with_totp
from tests.test_donations import bearer, code
from tests.test_media import picture, send

pytestmark = pytest.mark.django_db
JSON = "application/json"
LAT, LNG = 13.535, 2.075
NIAMEY = ZoneInfo("Africa/Niamey")
_numbers = iter(range(100, 999))


@pytest.fixture(autouse=True)
def _immediate(eager_celery: None, monkeypatch: pytest.MonkeyPatch) -> None:
    """Tâches et réactions « après validation » exécutées aussitôt dans le test."""
    monkeypatch.setattr(transaction, "on_commit", lambda func, using=None, robust=False: func())


@contextmanager
def at(moment: datetime) -> Iterator[None]:
    """Fige l'heure du serveur : un test du code QR ne dépend pas du passage d'une période."""
    with patch("django.utils.timezone.now", return_value=moment):
        yield


def person(name: str = "Habitant", *, joined_days: int = 90) -> User:
    return User.objects.create_user(
        f"+22790000{next(_numbers)}",
        full_name=name,
        date_joined=timezone.now() - timedelta(days=joined_days),
    )


class Team:
    def __init__(
        self, name: str = "Lazaret", commune: str = "Niamey III", state: str = "OPEN"
    ) -> None:
        self.quartier = Quartier.objects.create(
            commune=Commune.objects.get(name=commune), name=name, slug=name.lower(),
            center=Point(LNG, LAT, srid=4326), state=state,
        )  # fmt: skip
        self.animator = self.join("Ibrahim Garba", Membership.Role.ANIMATOR)
        self.member = self.join("Awa Issa")

    def join(self, name: str = "Voisin", role: str = "MEMBER", verified_days: int = 0) -> User:
        user = person(name)
        Membership.objects.create(
            user=user,
            quartier=self.quartier,
            role=role,
            verified_by="GPS" if verified_days else "NONE",
            verified_at=timezone.now() - timedelta(days=verified_days) if verified_days else None,
        )
        return user

    def event(self, start_in: timedelta = timedelta(minutes=-10), **fields: Any) -> Event:
        starts = timezone.now() + start_in
        defaults: dict[str, Any] = {
            "quartier": self.quartier, "type": "SALUBRITE", "title": "Grand nettoyage",
            "location": Point(LNG, LAT, srid=4326), "starts_at": starts,
            "ends_at": starts + timedelta(hours=2), "created_by": self.animator,
            "address": "Place du marché",
            "status": "ONGOING" if start_in < timedelta() else "PLANNED",
        }  # fmt: skip
        return Event.objects.create(**{**defaults, **fields})


def payload(**body: Any) -> dict[str, Any]:
    start = timezone.now() + timedelta(days=3)
    return {
        "type": "SALUBRITE",
        "title": "Grand nettoyage de la rue",
        "description": "Apportez des gants.",
        "address": "Place du marché",
        "lat": LAT,
        "lng": LNG,
        "startsAt": start.isoformat(),
        "endsAt": (start + timedelta(hours=2)).isoformat(),
        "maxParticipants": 30,
        "equipment": "Balais, sacs",
        **body,
    }


def create(client: Client, user: User, **body: Any) -> Any:
    return client.post("/api/v1/events", payload(**body), content_type=JSON, headers=bearer(user))


def post(client: Client, user: User | None, path: str, body: Any = None) -> Any:
    headers = bearer(user) if user else {}
    return client.post(f"/api/v1{path}", body or {}, content_type=JSON, headers=headers)


def check_in(client: Client, user: User, event: Event, **body: Any) -> Any:
    data = {"code": services.code_at(event, timezone.now()), "lat": LAT, "lng": LNG, **body}
    return post(client, user, f"/events/{event.id}/checkins", data)


def present(event: Event, count: int) -> None:
    for _ in range(count):
        EventParticipant.objects.create(
            event=event, user=person(), checked_in_at=timezone.now(),
            checkin_location=Point(LNG, LAT, srid=4326),
        )  # fmt: skip


def photos(
    event: Event, owner: User, *, before: int = 2, after: int = 2, late: bool = False
) -> None:
    received = event.ends_at + timedelta(hours=5) if late else event.starts_at
    for purpose, count in (("BEFORE", before), ("AFTER", after)):
        for _ in range(count):
            Media.objects.create(
                owner=owner, purpose=purpose, original_key=f"originals/{uuid4()}",
                mime_type="image/jpeg", status=Media.Status.READY, received_at=received,
                target_type=ContentType.objects.get_for_model(Event), target_id=event.id,
                public_key=f"media/{uuid4()}.webp", thumb_key=f"media/{uuid4()}-thumb.webp",
            )  # fmt: skip


def closed(team: Team, **fields: Any) -> Event:
    return team.event(
        start_in=timedelta(hours=-5),
        status="DONE",
        closed_at=timezone.now() - timedelta(hours=1),
        **fields,
    )


# Création (SEA-01, RG-SEA-01, RG-SEA-02) ------------------------------------------------------


def test_sea_01_animator_creates_and_members_are_told(client: Client) -> None:
    team = Team()
    follower = person("Diaspora")
    Follow.objects.create(user=follower, quartier=team.quartier)
    created = create(client, team.animator)
    assert created.status_code == 201
    body = created.json()
    assert body["status"] == "PLANNED" and body["countsForRanking"] is True
    assert body["location"] == {"lat": LAT, "lng": LNG} and body["createdBy"] == "Ibrahim Garba"
    assert body["permissions"]["canEdit"] and not body["permissions"]["canShowCode"]
    event = Event.objects.get(pk=body["id"])
    assert event.checkin_secret not in created.content.decode()
    told = set(Notification.objects.filter(type="EVENT_CREATED").values_list("user_id", flat=True))
    assert told == {team.member.id, follower.id}
    assert AuditLog.objects.filter(action="event.create", entity_id=str(event.id)).exists()


def test_sea_01_rights_and_validation(client: Client) -> None:
    team = Team()
    assert create(client, team.member).status_code == 403
    assert client.post("/api/v1/events", payload(), content_type=JSON).status_code == 401
    assert create(client, person("Sans quartier")).status_code == 403
    start = timezone.now() + timedelta(days=2)
    short = create(client, team.animator, endsAt=(start + timedelta(minutes=10)).isoformat(),
                   startsAt=start.isoformat())  # fmt: skip
    assert code(short) == "VALIDATION_ERROR"
    long = create(client, team.animator, endsAt=(start + timedelta(hours=9)).isoformat(),
                  startsAt=start.isoformat())  # fmt: skip
    assert long.status_code == 422
    past = timezone.now() - timedelta(hours=1)
    gone = create(client, team.animator, startsAt=past.isoformat(),
                  endsAt=(past + timedelta(hours=1)).isoformat())  # fmt: skip
    assert gone.status_code == 422
    assert create(client, team.animator, projectId=str(uuid4())).status_code == 422
    Membership.objects.filter(user=team.animator).update(
        role_until=timezone.localdate() - timedelta(days=1)
    )
    assert create(client, team.animator).status_code == 403


def test_rg_sea_01_02_what_counts_for_the_ranking(client: Client) -> None:
    team = Team()
    soon = timezone.now() + timedelta(hours=5)
    late = create(client, team.animator, startsAt=soon.isoformat(),
                  endsAt=(soon + timedelta(hours=1)).isoformat())  # fmt: skip
    assert late.json()["countsForRanking"] is False  # créée moins de 24 h avant
    monday = (timezone.now() + timedelta(days=14)).astimezone(NIAMEY)
    monday = (monday - timedelta(days=monday.weekday())).replace(hour=8, minute=0, second=0)
    flags = []
    for offset in range(4):
        start = monday + timedelta(days=offset)
        made = create(client, team.animator, startsAt=start.isoformat(),
                      endsAt=(start + timedelta(hours=1)).isoformat())  # fmt: skip
        flags.append(made.json()["countsForRanking"])
    assert flags == [True, True, True, False]  # 3 séances comptées par semaine
    other = Team("Kirkissoye", state="CONSTITUTION")
    assert create(client, other.animator).json()["countsForRanking"] is False  # RG-QRT-04


def test_sea_01_update_and_cancel(client: Client) -> None:
    team = Team()
    body = create(client, team.animator).json()
    post(client, team.member, f"/events/{body['id']}/registration")
    patch_url = f"/api/v1/events/{body['id']}"
    denied = client.patch(patch_url, {"title": "Piratage"}, content_type=JSON,
                          headers=bearer(team.member))  # fmt: skip
    assert denied.status_code == 403
    start = timezone.now() + timedelta(days=5)
    moved = client.patch(
        patch_url,
        {"startsAt": start.isoformat(), "endsAt": (start + timedelta(hours=3)).isoformat(),
         "title": "Nettoyage décalé", "lat": 13.6, "lng": 2.1, "maxParticipants": 12},
        content_type=JSON, headers=bearer(team.animator),
    )  # fmt: skip
    assert moved.status_code == 200 and moved.json()["title"] == "Nettoyage décalé"
    assert moved.json()["maxParticipants"] == 12
    assert Notification.objects.filter(user=team.member, type="EVENT_CHANGED").exists()
    assert post(client, team.member, f"/events/{body['id']}/cancel").status_code == 403
    cancelled = post(client, team.animator, f"/events/{body['id']}/cancel")
    assert cancelled.json()["status"] == "CANCELLED"
    assert Notification.objects.filter(user=team.member, type="EVENT_CANCELLED").exists()
    assert code(post(client, team.animator, f"/events/{body['id']}/cancel")) == "EVENT_WRONG_STATE"
    late = client.patch(patch_url, {"title": "Encore"}, content_type=JSON,
                        headers=bearer(team.animator))  # fmt: skip
    assert code(late) == "EVENT_WRONG_STATE"


# Inscription (SEA-02) -------------------------------------------------------------------------


def test_sea_02_register_full_and_unregister(client: Client) -> None:
    team = Team()
    event = team.event(timedelta(days=2), max_participants=1)
    url = f"/events/{event.id}/registration"
    assert post(client, None, url).status_code == 401
    assert post(client, team.member, url).json()["registered"] is True
    assert post(client, team.member, url).status_code == 200  # sans doublon
    assert event.participants.count() == 1
    assert code(post(client, team.animator, url)) == "EVENT_FULL"
    seen = client.get(f"/api/v1/events/{event.id}", headers=bearer(team.animator)).json()
    assert seen["registeredCount"] == 1 and not seen["permissions"]["canRegister"]
    removed = client.delete(f"/api/v1{url}", headers=bearer(team.member))
    assert removed.json()["registered"] is False and event.participants.count() == 0
    assert client.delete(f"/api/v1{url}", headers=bearer(team.member)).status_code == 200
    assert client.delete(f"/api/v1{url}").status_code == 401
    started = team.event()
    post(client, team.member, f"/events/{started.id}/registration")
    refused = client.delete(
        f"/api/v1/events/{started.id}/registration", headers=bearer(team.member)
    )
    assert code(refused) == "EVENT_WRONG_STATE"
    check_in(client, team.member, started)
    refused = client.delete(
        f"/api/v1/events/{started.id}/registration", headers=bearer(team.member)
    )
    assert code(refused) == "ALREADY_CHECKED_IN"
    over = team.event(status="CANCELLED")
    assert code(post(client, team.member, f"/events/{over.id}/registration")) == "EVENT_WRONG_STATE"


# QR rotatif et présence (SEA-04, RG-SEA-03 à 06, CA-SEA-01, CA-SEA-02) ------------------------


def test_rg_sea_03_code_is_for_the_animator_inside_the_window(client: Client) -> None:
    team = Team()
    event = team.event()
    url = f"/api/v1/events/{event.id}/checkin-code"
    answer = client.get(url, headers=bearer(team.animator))
    assert answer.status_code == 200
    assert len(answer.json()["code"]) == 6 and 1 <= answer.json()["expiresIn"] <= 30
    assert client.get(url, headers=bearer(team.member)).status_code == 403
    assert client.get(url).status_code == 401
    moderator = person("Modératrice")
    User.objects.filter(pk=moderator.pk).update(platform_role=User.Role.MODERATOR)
    assert client.get(url, headers=bearer(User.objects.get(pk=moderator.pk))).status_code == 200
    early = team.event(timedelta(hours=2))
    closed_url = f"/api/v1/events/{early.id}/checkin-code"
    assert code(client.get(closed_url, headers=bearer(team.animator))) == "CHECKIN_CLOSED"
    assert client.get(f"/api/v1/events/{uuid4()}/checkin-code",
                      headers=bearer(team.animator)).status_code == 404  # fmt: skip


def test_ca_sea_01_code_older_than_60_seconds_is_refused(client: Client) -> None:
    team = Team()
    event = team.event()
    moment = timezone.now().replace(microsecond=0)
    moment -= timedelta(seconds=int(moment.timestamp()) % 30)  # début d'une période de 30 s
    with at(moment + timedelta(seconds=5)):
        old = services.code_at(event, moment - timedelta(seconds=61))
        assert code(check_in(client, team.member, event, code=old)) == "CHECKIN_CODE_INVALID"
        previous = services.code_at(event, moment - timedelta(seconds=10))
        assert check_in(client, team.member, event, code=previous).status_code == 201


def test_ca_sea_02_presence_500_m_away_is_refused(client: Client) -> None:
    team = Team()
    event = team.event()
    far = check_in(client, team.member, event, lat=LAT + 0.0045)  # environ 500 m
    assert code(far) == "CHECKIN_TOO_FAR"
    assert not event.participants.filter(checked_in_at__isnull=False).exists()
    near = check_in(client, team.member, event, lat=LAT + 0.002)  # environ 220 m
    assert near.status_code == 201 and near.json()["checkedIn"] is True


def test_rg_sea_04_06_one_presence_and_new_accounts(client: Client) -> None:
    team = Team()
    event = team.event()
    assert check_in(client, team.member, event).json()["countsForScore"] is True
    assert code(check_in(client, team.member, event)) == "ALREADY_CHECKED_IN"
    newcomer = person("Nouveau", joined_days=0)
    answer = check_in(client, newcomer, event)
    assert answer.status_code == 201 and answer.json()["countsForScore"] is False
    assert post(client, None, f"/events/{event.id}/checkins", {
        "code": "123456", "lat": LAT, "lng": LNG,
    }).status_code == 401  # fmt: skip
    outside = team.event(timedelta(hours=3))
    assert code(check_in(client, team.member, outside)) == "CHECKIN_CLOSED"
    cancelled = team.event(status="CANCELLED")
    assert code(check_in(client, team.member, cancelled)) == "CHECKIN_CLOSED"
    assert check_in(client, team.member, event, code="12").status_code == 422


def test_rg_sea_05_offline_presence_is_checked_at_the_declared_time(client: Client) -> None:
    team = Team()
    event = team.event(timedelta(hours=-3), status="DONE", closed_at=timezone.now())
    scanned = event.starts_at + timedelta(minutes=20)
    valid = {"offline": True, "deviceTime": scanned.isoformat()}
    online = check_in(client, team.member, event, code=services.code_at(event, scanned))
    assert code(online) == "CHECKIN_CLOSED"  # une séance clôturée ne se pointe plus en direct
    missing = check_in(client, team.member, event, offline=True)
    assert code(missing) == "VALIDATION_ERROR"
    wrong = check_in(client, team.member, event, code=services.code_at(
        event, scanned + timedelta(minutes=5)), **valid)  # fmt: skip
    assert code(wrong) == "CHECKIN_CODE_INVALID"
    answer = check_in(client, team.member, event, code=services.code_at(event, scanned), **valid)
    assert answer.status_code == 201 and answer.json()["offline"] is True
    row = event.participants.get(user=team.member)
    assert row.checkin_offline and row.device_time == scanned
    outside = event.starts_at - timedelta(minutes=40)  # avant l'ouverture du pointage
    late = check_in(client, team.animator, event, code=services.code_at(event, outside),
                    offline=True, deviceTime=outside.isoformat())  # fmt: skip
    assert code(late) == "CHECKIN_CLOSED"
    old_event = team.event(timedelta(hours=-30), status="ONGOING")
    old = old_event.starts_at + timedelta(minutes=5)
    too_late = check_in(client, team.member, old_event, code=services.code_at(old_event, old),
                        offline=True, deviceTime=old.isoformat())  # fmt: skip
    assert code(too_late) == "CHECKIN_SYNC_TOO_LATE"
    future = timezone.now() + timedelta(minutes=10)
    assert code(check_in(client, team.member, old_event, offline=True,
                         deviceTime=future.isoformat())) == "CHECKIN_SYNC_TOO_LATE"  # fmt: skip


def test_b13_checkin_tries_are_limited(client: Client) -> None:
    team = Team()
    event = team.event()
    for _ in range(services.CHECKIN_TRIES):
        assert check_in(client, team.member, event, code="000000").status_code in (201, 422)
    limited = check_in(client, team.member, event, code="000000")
    assert limited.status_code == 429 and limited["Retry-After"]


# Photos (SEA-06, RG-SEA-08, CA-SEA-04, B8) ----------------------------------------------------


def test_ca_sea_04_photo_used_for_another_session_is_refused(
    client: Client, memory_media_storage: MemoryMediaStorage
) -> None:
    team = Team()
    first, second = team.event(), team.event()
    used = picture(seed=7)
    kept = send(client, memory_media_storage, team.animator, first, used, targetKind="event")
    assert kept["status"] == "READY"
    again = send(client, memory_media_storage, team.animator, second, used, targetKind="event",
                 purpose="AFTER")  # fmt: skip
    assert again["status"] == "REJECTED" and again["rejectionCode"] == "PHOTO_ALREADY_USED"
    detail = client.get(f"/api/v1/events/{first.id}").json()
    assert [photo["id"] for photo in detail["beforePhotos"]] == [kept["id"]]
    assert detail["beforePhotos"][0]["late"] is False


def test_b16_only_the_animator_sends_photos_during_the_session(client: Client) -> None:
    team = Team()
    event = team.event()
    body = {"purpose": "BEFORE", "mimeType": "image/jpeg", "sizeBytes": 1000,
            "targetKind": "event", "targetId": str(event.id)}  # fmt: skip
    assert post(client, team.animator, "/media/uploads", body).status_code == 201
    assert post(client, team.member, "/media/uploads", body).status_code == 403
    assert (
        post(client, team.animator, "/media/uploads", {**body, "purpose": "COVER"}).status_code
        == 422
    )
    early = team.event(timedelta(hours=5))
    refused = post(client, team.animator, "/media/uploads", {**body, "targetId": str(early.id)})
    assert code(refused) == "EVENT_PHOTOS_CLOSED"


def test_b8_photo_taken_far_away_is_flagged_without_rejection() -> None:
    team = Team()
    event = team.event()
    media = Media.objects.create(
        owner=team.animator, purpose="BEFORE", original_key="originals/x", mime_type="image/jpeg",
        target_type=ContentType.objects.get_for_model(Event), target_id=event.id,
        exif_location=Point(LNG, LAT + 0.002, srid=4326), status=Media.Status.READY,
    )  # fmt: skip
    services.photo_ready(media)
    event.refresh_from_db()
    assert event.photo_flagged is False
    media.exif_location = Point(LNG, LAT + 0.01, srid=4326)  # environ 1,1 km
    services.photo_ready(media)
    event.refresh_from_db()
    assert event.photo_flagged is True and media.status == Media.Status.READY
    media.exif_location = None
    services.photo_ready(media)


# Clôture (SEA-07, RG-SEA-07, CA-SEA-03, SPEC-04) ----------------------------------------------


def test_ca_sea_03_four_presences_cannot_close(client: Client) -> None:
    team = Team()
    event = team.event()
    photos(event, team.animator)
    present(event, 4)
    url = f"/events/{event.id}/close"
    assert code(post(client, team.animator, url)) == "EVENT_NOT_ENOUGH_ATTENDANCE"
    assert post(client, team.member, url).status_code == 403
    assert post(client, None, url).status_code == 401
    present(event, 1)
    reviewer = Team("Yantala").join("Évaluatrice", verified_days=40)
    done = post(client, team.animator, url)
    assert done.status_code == 200 and done.json()["status"] == "DONE" and done.json()["closedAt"]
    assert Notification.objects.filter(user=reviewer, type="EVENT_TO_REVIEW").exists()
    assert code(post(client, team.animator, url)) == "EVENT_WRONG_STATE"


def test_rg_sea_07_photos_required_and_session_must_have_started(client: Client) -> None:
    team = Team()
    event = team.event()
    present(event, 5)
    photos(event, team.animator, before=2, after=1)
    assert code(post(client, team.animator, f"/events/{event.id}/close")) == "EVENT_PHOTOS_MISSING"
    future = team.event(timedelta(hours=3))
    assert code(post(client, team.animator, f"/events/{future.id}/close")) == "EVENT_WRONG_STATE"
    setting = Setting.objects.get(key="event.min_photos")
    setting.value = "invalide"
    setting.save()  # Le signal vide le cache des paramètres.
    assert services.minimum_photos() == (2, 2)


def test_spec_04_late_photos_go_to_the_moderator(client: Client) -> None:
    team = Team()
    event = team.event(timedelta(hours=-6), status="ONGOING")
    present(event, 5)
    photos(event, team.animator, before=2, after=0)
    photos(event, team.animator, before=0, after=2, late=True)
    url = f"/events/{event.id}/close"
    assert code(post(client, team.animator, url)) == "EVENT_PHOTOS_LATE"
    detail = client.get(f"/api/v1/events/{event.id}").json()
    assert [photo["late"] for photo in detail["afterPhotos"]] == [True, True]
    answer = post(client, team.animator, url, {"acceptLate": True})
    assert answer.json()["status"] == "DONE" and answer.json()["moderationPending"] is True
    event.refresh_from_db()
    assert event.moderation_reason == "LATE_PHOTOS"
    # Elle ne passe pas par la file des revues : seul le modérateur tranche.
    reviewer = Team("Yantala").join("Évaluatrice", verified_days=40)
    assert client.get("/api/v1/reviews/queue", headers=bearer(reviewer)).json()["items"] == []
    moderator = person("Modératrice")
    decided = services.moderate(
        event.id, moderator, approve=True, cleanliness=4, comment="Réseau coupé."
    )
    assert decided.status == "VALIDATED" and decided.moderation_reason == ""
    assert EventReview.objects.get(event=event, reviewer=moderator).cleanliness_score == 4
    assert Notification.objects.filter(user=team.animator, type="EVENT_VALIDATED").exists()
    assert AuditLog.objects.filter(action="event.moderate", entity_id=str(event.id)).exists()
    with pytest.raises(ApiError):
        services.moderate(event.id, moderator, approve=False, cleanliness=None, comment="Encore")


# Revues (SEA-08, RG-SEA-09 à 11, P7) ----------------------------------------------------------


def test_rg_sea_09_who_can_review_and_what_they_see(client: Client) -> None:
    team = Team()
    event = closed(team)
    neighbours = Team("Yantala")
    reviewer = neighbours.join("Évaluatrice", verified_days=40)
    queue = client.get("/api/v1/reviews/queue", headers=bearer(reviewer))
    assert [item["id"] for item in queue.json()["items"]] == [str(event.id)]
    assert queue.json()["claim"] is None
    assert client.get("/api/v1/reviews/queue").status_code == 401
    recent = neighbours.join("Récent", verified_days=10)
    assert (
        code(client.get("/api/v1/reviews/queue", headers=bearer(recent))) == "REVIEWER_NOT_ELIGIBLE"
    )
    unverified = neighbours.join("Non vérifié")
    assert post(client, unverified, f"/reviews/{event.id}/claim").status_code == 403
    assert (
        client.get("/api/v1/reviews/queue", headers=bearer(person("Sans quartier"))).status_code
        == 403
    )
    same_quartier = team.join("Voisine", verified_days=40)
    assert client.get("/api/v1/reviews/queue", headers=bearer(same_quartier)).json()["items"] == []
    assert post(client, same_quartier, f"/reviews/{event.id}/claim").status_code == 403
    other_commune = Team("Gamkale", commune="Niamey I").join("Loin", verified_days=40)
    assert client.get("/api/v1/reviews/queue", headers=bearer(other_commune)).json()["items"] == []
    attended = neighbours.join("Présent", verified_days=40)
    EventParticipant.objects.create(event=event, user=attended, checked_in_at=timezone.now())
    assert client.get("/api/v1/reviews/queue", headers=bearer(attended)).json()["items"] == []


def test_rg_sea_09_claim_is_reserved_24_hours(client: Client) -> None:
    team = Team()
    first_event, second_event = closed(team), closed(team)
    neighbours = Team("Yantala")
    reviewer = neighbours.join("Évaluatrice", verified_days=40)
    rival = neighbours.join("Rival", verified_days=40)
    claimed = post(client, reviewer, f"/reviews/{first_event.id}/claim")
    assert claimed.status_code == 200 and claimed.json()["eventId"] == str(first_event.id)
    assert post(client, reviewer, f"/reviews/{first_event.id}/claim").status_code == 200
    assert code(post(client, reviewer, f"/reviews/{second_event.id}/claim")) == "REVIEW_IN_PROGRESS"
    assert code(post(client, rival, f"/reviews/{first_event.id}/claim")) == "REVIEW_ALREADY_CLAIMED"
    seen = client.get("/api/v1/reviews/queue", headers=bearer(rival)).json()
    assert [item["id"] for item in seen["items"]] == [str(second_event.id)]
    mine = client.get("/api/v1/reviews/queue", headers=bearer(reviewer)).json()
    assert mine["claim"]["eventId"] == str(first_event.id)
    EventReview.objects.filter(event=first_event).update(
        claimed_at=timezone.now() - timedelta(hours=25)
    )
    expired = post(
        client, reviewer, f"/reviews/{first_event.id}", {"isValid": True, "cleanlinessScore": 4}
    )
    assert code(expired) == "REVIEW_NOT_CLAIMED"
    assert post(client, rival, f"/reviews/{first_event.id}/claim").status_code == 200
    assert post(client, reviewer, f"/reviews/{uuid4()}/claim").status_code == 404


def test_rg_sea_09_never_the_same_quartier_twice_in_a_row(client: Client) -> None:
    team = Team()
    first_event, second_event = closed(team), closed(team)
    reviewer = Team("Yantala").join("Évaluatrice", verified_days=40)
    post(client, reviewer, f"/reviews/{first_event.id}/claim")
    post(client, reviewer, f"/reviews/{first_event.id}", {"isValid": True, "cleanlinessScore": 5})
    assert client.get("/api/v1/reviews/queue", headers=bearer(reviewer)).json()["items"] == []
    assert post(client, reviewer, f"/reviews/{second_event.id}/claim").status_code == 403


def review(client: Client, user: User, event: Event, valid: bool, comment: str = "") -> Any:
    post(client, user, f"/reviews/{event.id}/claim")
    return post(client, user, f"/reviews/{event.id}",
                {"isValid": valid, "cleanlinessScore": 4, "comment": comment})  # fmt: skip


def test_rg_sea_10_one_valid_review_validates(client: Client) -> None:
    team = Team()
    event = closed(team)
    EventParticipant.objects.create(event=event, user=team.member, checked_in_at=timezone.now())
    reviewer = Team("Yantala").join("Évaluatrice", verified_days=40)
    answer = review(client, reviewer, event, True)
    assert answer.status_code == 200 and answer.json()["status"] == "VALIDATED"
    event.refresh_from_db()
    assert event.validated_at is not None
    assert client.get(f"/api/v1/events/{event.id}").json()["cleanlinessScore"] == 4.0
    for user in (team.animator, team.member):
        assert Notification.objects.filter(user=user, type="EVENT_VALIDATED").exists()


def test_rg_sea_10_two_invalid_reviews_reject(client: Client) -> None:
    team = Team()
    event = closed(team)
    neighbours = Team("Yantala")
    first, second = (neighbours.join(name, verified_days=40) for name in ("Une", "Deux"))
    assert code(review(client, first, event, False)) == "VALIDATION_ERROR"  # commentaire exigé
    answer = post(client, first, f"/reviews/{event.id}",
                  {"isValid": False, "cleanlinessScore": 1, "comment": "Rien vu."})  # fmt: skip
    assert answer.json()["status"] == "DONE"
    queue = client.get("/api/v1/reviews/queue", headers=bearer(second)).json()
    assert queue["items"][0]["secondReview"] is True
    # A9 : les autres évaluateurs sont prévenus qu'une seconde revue est attendue.
    assert Notification.objects.filter(user=second, type="EVENT_TO_REVIEW").exists()
    assert not Notification.objects.filter(user=first, type="EVENT_TO_REVIEW").exists()
    final = review(client, second, event, False, "Photos sans rapport.")
    assert final.json()["status"] == "REJECTED"
    assert Notification.objects.filter(user=team.animator, type="EVENT_REJECTED").exists()


def test_rg_sea_10_divergent_reviews_go_to_the_moderator(client: Client) -> None:
    team = Team()
    event = closed(team)
    neighbours = Team("Yantala")
    first, second = (neighbours.join(name, verified_days=40) for name in ("Une", "Deux"))
    review(client, first, event, False, "Le lieu ne correspond pas.")
    answer = review(client, second, event, True)
    assert answer.json()["status"] == "DONE"
    event.refresh_from_db()
    assert event.moderation_reason == "DIVERGENT"
    third = neighbours.join("Trois", verified_days=40)
    assert client.get("/api/v1/reviews/queue", headers=bearer(third)).json()["items"] == []


# Tâches planifiées (B11, SEA-03, RG-SEA-11) ---------------------------------------------------


def test_b11_status_moves_to_ongoing_at_start_time() -> None:
    team = Team()
    due = team.event(timedelta(minutes=-1), status="PLANNED")
    later = team.event(timedelta(hours=1))
    assert update_event_statuses() == 1
    due.refresh_from_db()
    later.refresh_from_db()
    assert (due.status, later.status) == ("ONGOING", "PLANNED")


def test_sea_03_reminders_once_and_never_at_night() -> None:
    team = Team()
    evening = timezone.now().astimezone(NIAMEY).replace(hour=18, minute=30, second=0, microsecond=0)
    tomorrow = evening + timedelta(hours=14)
    event = team.event(status="PLANNED", starts_at=tomorrow, ends_at=tomorrow + timedelta(hours=2))
    EventParticipant.objects.create(event=event, user=team.member)
    with at(evening - timedelta(hours=2)):
        assert services.send_reminders()["day_before"] == 0
    with at(evening):
        assert send_event_reminders() == {"day_before": 1, "hour_before": 0}
        assert services.send_reminders()["day_before"] == 0  # jamais deux fois
    sms = SmsMessage.objects.get(template="event_reminder")
    assert "demain" in sms.body and len(sms.body) <= 160
    # 1 h avant une séance de 8 h 30 : 7 h 45, en journée.
    with at(tomorrow - timedelta(minutes=45)):
        assert services.send_reminders()["hour_before"] == 1
    assert SmsMessage.objects.filter(template="event_reminder").count() == 2
    dawn = (evening + timedelta(days=2)).replace(hour=7, minute=0)
    early = team.event(status="PLANNED", starts_at=dawn, ends_at=dawn + timedelta(hours=2))
    EventParticipant.objects.create(event=early, user=team.member)
    # 1 h avant une séance de 7 h : 6 h 15, le rappel reste dans l'application (A9).
    with at(dawn - timedelta(minutes=45)):
        assert services.send_reminders()["hour_before"] == 1
    assert SmsMessage.objects.filter(template="event_reminder").count() == 2
    assert Notification.objects.filter(user=team.member, type="EVENT_REMINDER").count() == 3


def test_rg_sea_11_no_review_after_72_hours_goes_to_the_moderator() -> None:
    team = Team()
    old = team.event(
        timedelta(days=-5), status="DONE", closed_at=timezone.now() - timedelta(hours=73)
    )
    held = team.event(
        timedelta(days=-5), status="DONE", closed_at=timezone.now() - timedelta(hours=73)
    )
    recent = closed(team)
    reviewer, stale = person("Évaluatrice"), person("Oublieux")
    EventReview.objects.create(event=held, reviewer=reviewer)
    EventReview.objects.create(event=recent, reviewer=stale,
                               claimed_at=timezone.now() - timedelta(hours=25))  # fmt: skip
    assert process_review_queue() == {"released": 1, "to_moderation": 1}
    old.refresh_from_db()
    held.refresh_from_db()
    assert old.moderation_reason == "NO_REVIEW" and held.moderation_reason == ""
    assert not EventReview.objects.filter(event=recent).exists()


# Lecture publique et back-office --------------------------------------------------------------


def test_qrt_06_public_lists_never_expose_people_or_secret(client: Client) -> None:
    team = Team()
    upcoming, past = team.event(timedelta(days=2)), closed(team)
    EventParticipant.objects.create(event=past, user=team.member, checked_in_at=timezone.now())
    url = f"/api/v1/quartiers/{team.quartier.id}/events"
    assert [e["id"] for e in client.get(url, {"when": "upcoming"}).json()["items"]] == [
        str(upcoming.id)
    ]
    listed = client.get(url, {"when": "past"}).json()["items"]
    assert listed[0]["id"] == str(past.id) and listed[0]["presentCount"] == 1
    assert len(client.get(url).json()["items"]) == 2
    page = client.get(url, {"limit": 1}).json()
    assert page["nextCursor"] == "1"
    assert client.get(url, {"when": "demain"}).status_code == 422
    assert client.get(f"/api/v1/quartiers/{uuid4()}/events").status_code == 404
    detail = client.get(f"/api/v1/events/{past.id}")
    text = detail.content.decode()
    assert past.checkin_secret not in text and team.member.phone not in text
    assert "Awa Issa" not in text
    assert detail.json()["participation"]["registered"] is False
    assert client.get(f"/api/v1/events/{uuid4()}").status_code == 404


def test_p4_my_sessions(client: Client) -> None:
    team = Team()
    event = team.event()
    check_in(client, team.member, event)
    mine = client.get("/api/v1/me/events", headers=bearer(team.member)).json()
    assert mine[0]["id"] == str(event.id) and mine[0]["checkedIn"] is True
    assert client.get("/api/v1/me/events").status_code == 401
    detail = client.get(f"/api/v1/events/{event.id}", headers=bearer(team.member)).json()
    assert detail["participation"]["checkedIn"] and not detail["permissions"]["canCheckIn"]


@pytest.mark.urls("tests.admin_urls")
def test_sea_09_back_office_moderation_action(client: Client) -> None:
    team = Team()
    event = closed(team, moderation_reason="NO_REVIEW", moderation_requested_at=timezone.now())
    other = closed(team)
    admin = User.objects.create_superuser(
        "+22790000898", "mot-de-passe-de-test-123", full_name="Admin"
    )
    login_with_totp(client, admin)
    url = reverse("admin:events_event_changelist")
    selected = {"_selected_action": [str(event.pk)], "action": "moderate_events"}
    form = client.post(url, selected)
    assert form.status_code == 200 and "Note de propreté" in form.content.decode()
    client.post(
        url, {**selected, "apply": "1", "decision": "approve", "comment": "Séance vérifiée"}
    )
    event.refresh_from_db()
    assert event.status == "DONE"  # note exigée pour valider
    client.post(url, {**selected, "apply": "1", "decision": "approve", "cleanliness": "4",
                      "comment": "Séance vérifiée"})  # fmt: skip
    event.refresh_from_db()
    assert event.status == "VALIDATED"
    client.post(url, {"_selected_action": [str(other.pk)], "action": "moderate_events"})
    other.refresh_from_db()
    assert other.status == "DONE"
    plain = User.objects.create_user(
        "+22790000897", "mot-de-passe-de-test-123", full_name="Staff", is_staff=True
    )
    second = Client()
    login_with_totp(second, plain)
    target = closed(team, moderation_reason="DIVERGENT", moderation_requested_at=timezone.now())
    attempt = {"_selected_action": [str(target.pk)], "action": "moderate_events", "apply": "1"}
    second.post(url, {**attempt, "decision": "reject", "comment": "Essai"})
    target.refresh_from_db()
    assert target.status == "DONE"
