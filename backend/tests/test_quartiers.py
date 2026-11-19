"""A8.2, B10, B20 et B22.4 — quartiers, détection, adhésion, vérification, suivis, import."""

from datetime import timedelta
from decimal import Decimal
from io import StringIO
from typing import Any
from uuid import uuid4

import pytest
from django.contrib.gis.geos import MultiPolygon, Point, Polygon
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from apps.audit.models import AuditLog
from apps.communities.models import Follow, Membership, Vouch
from apps.communities.services import season_window
from apps.core.errors import ApiError
from apps.geo import services as geo
from apps.geo.importer import import_quartiers
from apps.geo.models import Commune, Quartier
from apps.ledger.models import LedgerAccount
from apps.ranking.models import QuartierScore, Season
from apps.users import tokens
from apps.users.models import AuthSession, User
from tests.helpers import login_with_totp

pytestmark = pytest.mark.django_db
JSON = "application/json"
# Lazaret (Niamey) : un carré d'environ 1 km autour de 13,535 N ; 2,075 E.
LAZARET = (13.535, 2.075)


def square(lat: float, lng: float, half: float = 0.005) -> MultiPolygon:
    ring = [
        (lng - half, lat - half),
        (lng + half, lat - half),
        (lng + half, lat + half),
        (lng - half, lat + half),
        (lng - half, lat - half),
    ]
    return MultiPolygon(Polygon(ring, srid=4326), srid=4326)


def make_quartier(
    name: str, lat: float, lng: float, *, polygon: bool = True, **extra: Any
) -> Quartier:
    commune = Commune.objects.get(name=extra.pop("commune", "Niamey III"))
    return Quartier.objects.create(
        commune=commune,
        name=name,
        slug=extra.pop("slug", name.lower().replace(" ", "-")),
        center=extra.pop("center", Point(lng, lat, srid=4326)),
        boundary=square(lat, lng) if polygon else None,
        **extra,
    )


def citizen(phone: str, name: str = "Habitant") -> User:
    return User.objects.create_user(phone, full_name=name)


def token_for(user: User) -> dict[str, Any]:
    session = AuthSession.objects.create(
        user=user,
        refresh_token_hash=tokens.hash_refresh_token(uuid4().hex),
        expires_at=timezone.now() + timedelta(days=1),
    )
    return {
        "HTTP_AUTHORIZATION": "Bearer "
        + tokens.issue_access_token(user.id, session.id, user.platform_role)
    }


def locate(client: Client, lat: float, lng: float) -> Any:
    return client.get("/api/v1/quartiers/locate", {"lat": str(lat), "lng": str(lng)})


def code(response: Any) -> str:
    value: str = response.json()["error"]["code"]
    return value


@pytest.fixture
def lazaret() -> Quartier:
    return make_quartier("Lazaret", *LAZARET)


@pytest.fixture
def yantala() -> Quartier:
    return make_quartier("Yantala", 13.525, 2.09, commune="Niamey I")


# Référentiel et recherche (QRT-01, QRT-02) -----------------------------------------------------


def test_qrt_01_regions_and_communes(client: Client, lazaret: Quartier) -> None:
    regions = client.get("/api/v1/regions").json()
    assert [r["name"] for r in regions] == ["Niamey"]
    communes = client.get("/api/v1/communes", {"regionId": regions[0]["id"]}).json()
    assert len(communes) == 5
    assert {c["name"]: c["quartierCount"] for c in communes}["Niamey III"] == 1


def test_qrt_02_search_ignores_accents_and_paginates(client: Client) -> None:
    make_quartier("Cité Fayçal", 13.52, 2.11, slug="cite-faycal")
    make_quartier("Plateau", 13.51, 2.10, commune="Niamey I")
    for index in range(4):
        make_quartier(f"Talladjé {index}", 13.50 + index / 100, 2.13, commune="Niamey IV")
    hidden = make_quartier("Caché", 13.6, 2.2, is_active=False)
    assert [
        q["name"] for q in client.get("/api/v1/quartiers", {"q": "cite faycal"}).json()["items"]
    ] == ["Cité Fayçal"]
    by_commune = client.get("/api/v1/quartiers", {"q": "niamey iv"}).json()["items"]
    assert len(by_commune) == 4
    page = client.get("/api/v1/quartiers", {"limit": 3}).json()
    assert len(page["items"]) == 3 and page["nextCursor"]
    rest = client.get("/api/v1/quartiers", {"limit": 3, "cursor": page["nextCursor"]}).json()
    names = [q["name"] for q in page["items"] + rest["items"]]
    assert len(names) == 6 and len(set(names)) == 6 and hidden.name not in names
    assert rest["nextCursor"] is None
    commune_id = Commune.objects.get(name="Niamey I").id
    assert [
        q["name"]
        for q in client.get("/api/v1/quartiers", {"communeId": str(commune_id)}).json()["items"]
    ] == ["Plateau"]
    bad = client.get("/api/v1/quartiers", {"cursor": "pas-un-curseur"})
    assert bad.status_code == 422 and code(bad) == "VALIDATION_ERROR"


# Détection (QRT-03, RG-QRT-01, CA-QRT-01) ------------------------------------------------------


def test_ca_qrt_01_position_inside_lazaret_proposes_lazaret(
    client: Client, lazaret: Quartier
) -> None:
    make_quartier("Voisin", 13.545, 2.075)  # Centre à 1,1 km, mais la position est dans Lazaret.
    body = locate(client, 13.5365, 2.0762).json()
    assert body["match"] == "POLYGON"
    assert body["quartier"]["name"] == "Lazaret"
    assert body["communeName"] == "Niamey III"


def test_rg_qrt_01_nearest_center_then_commune_list_then_nothing(client: Client) -> None:
    make_quartier("Sans limites", 13.50, 2.10, polygon=False)
    make_quartier("Autre", 13.47, 2.10, polygon=False)
    near = locate(client, 13.508, 2.10).json()
    assert near["match"] == "NEAREST" and near["quartier"]["name"] == "Sans limites"
    assert 800 < near["distanceM"] < 1000
    far = locate(client, 13.60, 2.10).json()
    assert far["match"] == "COMMUNE" and far["quartier"] is None
    assert [q["name"] for q in far["candidates"]] == ["Autre", "Sans limites"]
    paris = locate(client, 48.85, 2.35).json()
    assert paris["match"] == "NONE" and paris["candidates"] == []
    assert locate(client, 120, 2).status_code == 422


# Page quartier et carte (QRT-06, QRT-07, RG-QRT-06) --------------------------------------------


def test_qrt_06_page_shows_counts_team_and_never_member_names(
    client: Client, lazaret: Quartier
) -> None:
    animator = citizen("+22790000001", "Ibrahim Animateur")
    member = citizen("+22790000002", "Aïcha Membre")
    Membership.objects.create(
        user=animator, quartier=lazaret, role=Membership.Role.ANIMATOR, verified_by="GPS"
    )
    Membership.objects.create(user=member, quartier=lazaret)
    Follow.objects.create(user=member, quartier=lazaret)
    response = client.get("/api/v1/quartiers/lazaret")
    body = response.json()
    assert body["memberCount"] == 2 and body["verifiedMemberCount"] == 1
    assert body["followerCount"] == 1 and body["fundBalance"] == 0
    assert body["state"] == "CONSTITUTION" and body["acceptsDonations"] is False
    assert body["team"] == [
        {"fullName": "Ibrahim Animateur", "role": "ANIMATOR", "roleUntil": None}
    ]
    content = response.content.decode()
    assert "Aïcha" not in content and "+227" not in content
    team = client.get(f"/api/v1/quartiers/{lazaret.id}/team").json()
    assert [m["fullName"] for m in team] == ["Ibrahim Animateur"]
    assert client.get("/api/v1/quartiers/inconnu").status_code == 404
    assert client.get(f"/api/v1/quartiers/{uuid4()}/team").status_code == 404


def test_qrt_07_map_colors_quartiers_by_score(
    client: Client, lazaret: Quartier, yantala: Quartier
) -> None:
    season = Season.objects.create(
        name="Novembre 2026",
        starts_at=timezone.now() - timedelta(days=5),
        ends_at=timezone.now() + timedelta(days=5),
    )
    QuartierScore.objects.create(season=season, quartier=lazaret, eligible=True, total=Decimal(850))
    features = {f["name"]: f for f in client.get("/api/v1/quartiers/map").json()}
    assert features["Lazaret"]["scoreLevel"] == 5 and features["Yantala"]["scoreLevel"] is None
    ring = features["Lazaret"]["polygons"][0][0]
    assert ring[0] == ring[-1] and len(ring) == 5
    detail = client.get("/api/v1/quartiers/lazaret").json()
    assert detail["score"]["level"] == 5 and detail["score"]["seasonName"] == "Novembre 2026"


# Adhésion (QRT-04, RG-QRT-02, CA-QRT-02) -------------------------------------------------------


def test_qrt_04_join_then_one_change_per_season(
    client: Client, lazaret: Quartier, yantala: Quartier
) -> None:
    user = citizen("+22790000003")
    headers = token_for(user)
    first = client.put(f"/api/v1/quartiers/{lazaret.id}/membership", **headers)
    assert first.status_code == 200
    assert first.json()["quartier"]["slug"] == "lazaret" and first.json()["nextChangeAt"] is None
    assert client.put(f"/api/v1/quartiers/{lazaret.id}/membership", **headers).status_code == 200
    Membership.objects.filter(user=user).update(
        role=Membership.Role.TREASURER, verified_by=Membership.Verification.GPS
    )
    moved = client.put(f"/api/v1/quartiers/{yantala.id}/membership", **headers)
    assert moved.status_code == 200
    body = moved.json()
    assert body["quartier"]["slug"] == "yantala"
    assert body["role"] == "MEMBER" and body["isVerified"] is False
    assert body["nextChangeAt"] is not None

    again = client.put(f"/api/v1/quartiers/{lazaret.id}/membership", **headers)
    assert again.status_code == 409
    assert code(again) == "MEMBERSHIP_CHANGE_LIMIT"
    assert "Prochain changement possible le" in again.json()["error"]["message"]
    assert Membership.objects.get(user=user).quartier == yantala
    actions = list(AuditLog.objects.order_by("id").values_list("action", flat=True))
    assert actions == ["membership.join", "membership.change"]
    me = client.get("/api/v1/me", **headers).json()
    assert me["membership"]["quartier"]["slug"] == "yantala" and me["quartier"]["slug"] == "yantala"

    # Saison suivante : le changement redevient possible.
    Membership.objects.filter(user=user).update(
        changed_at=season_window().starts_at - timedelta(days=1)
    )
    assert client.put(f"/api/v1/quartiers/{lazaret.id}/membership", **headers).status_code == 200


def test_rg_qrt_02_season_window_follows_the_active_season() -> None:
    now = timezone.now()
    season = Season.objects.create(
        name="Saison", starts_at=now - timedelta(days=2), ends_at=now + timedelta(days=3)
    )
    window = season_window(now)
    assert (window.starts_at, window.ends_at) == (season.starts_at, season.ends_at)
    Season.objects.all().delete()
    fallback = season_window(now)
    assert fallback.starts_at.day == 1 and fallback.ends_at.day == 1


def test_qrt_04_membership_routes_require_an_active_account(
    client: Client, lazaret: Quartier
) -> None:
    assert client.put(f"/api/v1/quartiers/{lazaret.id}/membership").status_code == 401
    user = citizen("+22790000004")
    user.status = User.Status.SUSPENDED
    user.save()
    response = client.put(f"/api/v1/quartiers/{lazaret.id}/membership", **token_for(user))
    assert response.status_code == 403 and code(response) == "ACCOUNT_SUSPENDED"
    hidden = make_quartier("Masqué", 13.6, 2.2, is_active=False)
    active = citizen("+22790000005")
    assert (
        client.put(f"/api/v1/quartiers/{hidden.id}/membership", **token_for(active)).status_code
        == 404
    )


# Vérification de résidence (QRT-08, RG-QRT-03) -------------------------------------------------


def test_rg_qrt_03_gps_verification(client: Client, lazaret: Quartier) -> None:
    user = citizen("+22790000006")
    headers = token_for(user)

    def verify(lat: float, lng: float) -> Any:
        body = {"lat": lat, "lng": lng}
        return client.post("/api/v1/membership/verify-gps", body, content_type=JSON, **headers)

    assert code(verify(*LAZARET)) == "NOT_A_MEMBER"
    client.put(f"/api/v1/quartiers/{lazaret.id}/membership", **headers)
    far = verify(13.56, 2.075)
    assert far.status_code == 409 and code(far) == "RESIDENCE_NOT_CONFIRMED"
    assert "km du centre" in far.json()["error"]["message"]
    ok = verify(13.5365, 2.0762)
    assert ok.status_code == 200 and ok.json()["isVerified"] and ok.json()["verifiedBy"] == "GPS"
    assert verify(0, 0).status_code == 200  # Déjà vérifié : sans effet.
    assert AuditLog.objects.filter(action="membership.verify").count() == 1


def test_rg_qrt_03_gps_without_polygon_uses_1_5_km_around_center(client: Client) -> None:
    quartier = make_quartier("Sans polygone", 13.50, 2.10, polygon=False)
    nowhere = make_quartier("Nulle part", 13.4, 2.0, polygon=False, center=None, slug="nulle-part")
    user, other = citizen("+22790000007"), citizen("+22790000008")
    Membership.objects.create(user=user, quartier=quartier)
    Membership.objects.create(user=other, quartier=nowhere)
    body = {"lat": 13.512, "lng": 2.10}
    assert (
        client.post(
            "/api/v1/membership/verify-gps", body, content_type=JSON, **token_for(user)
        ).status_code
        == 200
    )
    response = client.post(
        "/api/v1/membership/verify-gps", body, content_type=JSON, **token_for(other)
    )
    assert (
        code(response) == "RESIDENCE_NOT_CONFIRMED"
        and "parrainer" in response.json()["error"]["message"]
    )


def test_rg_qrt_03_two_vouches_from_verified_neighbours(
    client: Client, lazaret: Quartier, yantala: Quartier
) -> None:
    sponsors = [citizen(f"+2279100000{i}", f"Parrain {i}") for i in range(3)]
    for sponsor in sponsors[:2]:
        Membership.objects.create(user=sponsor, quartier=lazaret, verified_by="GPS")
    Membership.objects.create(user=sponsors[2], quartier=lazaret)  # Non vérifié.
    newcomer = citizen("+22792000000", "Nouveau voisin")
    Membership.objects.create(user=newcomer, quartier=lazaret)
    stranger = citizen("+22793000000")
    Membership.objects.create(user=stranger, quartier=yantala)

    def vouch(sponsor: User, phone: str) -> Any:
        body = {"phone": phone}
        return client.post(
            "/api/v1/membership/vouch", body, content_type=JSON, **token_for(sponsor)
        )

    assert code(vouch(sponsors[2], "92 00 00 00")) == "FORBIDDEN"
    assert code(vouch(sponsors[0], "93 00 00 00")) == "VOUCHEE_NOT_FOUND"
    assert code(vouch(sponsors[0], "91 00 00 00")) == "VOUCHEE_NOT_FOUND"  # Lui-même.
    first = vouch(sponsors[0], "92 00 00 00")
    assert first.status_code == 200 and first.json() == {"voucheeVerified": False, "vouches": 1}
    assert code(vouch(sponsors[0], "92 00 00 00")) == "ALREADY_VOUCHED"
    second = vouch(sponsors[1], "+227 92 00 00 00").json()
    assert second == {"voucheeVerified": True, "vouches": 2}
    assert Membership.objects.get(user=newcomer).verified_by == Membership.Verification.VOUCHES
    assert code(vouch(sponsors[0], "92000000")) == "ALREADY_VERIFIED"
    assert vouch(sponsors[0], "abc").status_code == 422
    assert (
        client.post(
            "/api/v1/membership/vouch", {"phone": "92000000"}, content_type=JSON
        ).status_code
        == 401
    )
    assert Vouch.objects.count() == 2


def test_rg_qrt_03_vouches_are_rate_limited(client: Client, lazaret: Quartier) -> None:
    sponsor = citizen("+22791000009")
    Membership.objects.create(user=sponsor, quartier=lazaret, verified_by="MODERATOR")
    headers = token_for(sponsor)
    statuses = [
        client.post(
            "/api/v1/membership/vouch", {"phone": f"9400000{i}"}, content_type=JSON, **headers
        ).status_code
        for i in range(11)
    ]
    assert statuses[:10] == [404] * 10 and statuses[10] == 429


# Suivis (QRT-05) -------------------------------------------------------------------------------


def test_qrt_05_follow_and_unfollow(client: Client, lazaret: Quartier) -> None:
    user = citizen("+22790000010")
    headers = token_for(user)
    assert client.post(f"/api/v1/quartiers/{lazaret.id}/follow").status_code == 401
    followed = client.post(f"/api/v1/quartiers/{lazaret.id}/follow", **headers).json()
    assert followed == {"following": True, "followerCount": 1}
    assert (
        client.post(f"/api/v1/quartiers/{lazaret.id}/follow", **headers).json()["followerCount"]
        == 1
    )
    assert [q["slug"] for q in client.get("/api/v1/me", **headers).json()["followedQuartiers"]] == [
        "lazaret"
    ]
    assert client.delete(f"/api/v1/quartiers/{lazaret.id}/follow", **headers).json() == {
        "following": False,
        "followerCount": 0,
    }
    assert client.post(f"/api/v1/quartiers/{uuid4()}/follow", **headers).status_code == 404


# États (RG-QRT-04, RG-QRT-05, CA-QRT-03) -------------------------------------------------------


def test_ca_qrt_03_quartier_in_constitution_refuses_donations(lazaret: Quartier) -> None:
    with pytest.raises(ApiError) as refused:
        geo.ensure_accepts_donations(lazaret)
    assert refused.value.code == "QUARTIER_NOT_OPEN" and refused.value.status == 409
    assert "en constitution" in refused.value.message and "deux trésoriers" in refused.value.message


def test_rg_qrt_04_opening_requires_one_animator_and_two_treasurers(lazaret: Quartier) -> None:
    moderator = citizen("+22790000011")
    with pytest.raises(ApiError) as missing:
        geo.open_quartier(lazaret, moderator.id)
    assert missing.value.code == "QUARTIER_ROLES_MISSING"
    roles = [Membership.Role.ANIMATOR, Membership.Role.TREASURER, Membership.Role.TREASURER]
    for index, role in enumerate(roles):
        Membership.objects.create(user=citizen(f"+2279500000{index}"), quartier=lazaret, role=role)
    opened = geo.open_quartier(lazaret, moderator.id)
    assert opened.state == Quartier.State.OPEN
    geo.ensure_accepts_donations(opened)
    assert LedgerAccount.objects.filter(type="QUARTIER_COFFRE", quartier=lazaret).count() == 1
    assert geo.open_quartier(opened, moderator.id).state == Quartier.State.OPEN
    assert AuditLog.objects.filter(action="quartier.open").count() == 1


def test_rg_qrt_05_freeze_blocks_expenses_and_shows_a_banner(
    client: Client, lazaret: Quartier
) -> None:
    moderator = citizen("+22790000012")
    with pytest.raises(ApiError):
        geo.set_frozen(lazaret, moderator.id, True, "  ")
    geo.set_frozen(lazaret, moderator.id, True, "Vérification d'une dépense")
    lazaret.refresh_from_db()
    with pytest.raises(ApiError) as frozen:
        geo.ensure_expenses_allowed(lazaret)
    assert frozen.value.code == "QUARTIER_FROZEN"
    body = client.get("/api/v1/quartiers/lazaret").json()
    assert body["isFrozen"] and body["frozenReason"] == "Vérification d'une dépense"
    geo.set_frozen(lazaret, moderator.id, False)
    lazaret.refresh_from_db()
    geo.ensure_expenses_allowed(lazaret)
    assert client.get("/api/v1/quartiers/lazaret").json()["frozenReason"] == ""
    assert list(AuditLog.objects.values_list("action", flat=True).order_by("id")) == [
        "quartier.freeze",
        "quartier.unfreeze",
    ]


@pytest.mark.urls("tests.admin_urls")
def test_qrt_10_back_office_actions(client: Client, lazaret: Quartier) -> None:
    staff = User.objects.create_superuser(
        "+22790000099", "mot-de-passe-de-test-123", full_name="Modération"
    )
    login_with_totp(client, staff)
    url = reverse("admin:geo_quartier_changelist")
    selected = {"_selected_action": [str(lazaret.pk)]}
    response = client.post(url, {"action": "open_quartiers", **selected}, follow=True)
    assert "Il faut au moins un animateur" in response.content.decode()
    form = client.post(url, {"action": "freeze_quartiers", **selected})
    assert form.status_code == 200 and "Motif du gel" in form.content.decode()
    client.post(url, {"action": "freeze_quartiers", "apply": "1", "reason": "Enquête", **selected})
    lazaret.refresh_from_db()
    assert lazaret.is_frozen and lazaret.frozen_reason == "Enquête"
    client.post(url, {"action": "unfreeze_quartiers", **selected})
    lazaret.refresh_from_db()
    assert not lazaret.is_frozen
    change = client.get(reverse("admin:geo_quartier_change", args=[lazaret.pk])).content.decode()
    assert 'name="state"' not in change and 'name="is_frozen"' not in change


# Import (B21, QRT-09) --------------------------------------------------------------------------


POLYGON = (
    '{"type": "Polygon", "coordinates": '
    "[[[2.07, 13.53], [2.08, 13.53], [2.08, 13.54], [2.07, 13.54], [2.07, 13.53]]]}"
)
CSV = f"""région;commune;quartier;latitude du centre;longitude du centre;polygone GeoJSON
Niamey;Niamey III;Lazaret;13,535;2,075;{POLYGON}
Niamey;Niamey I;Yantala;13.525;2.09;
Tillabéri;Tillabéri;Centre;14.21;1.45;
"""


def test_b21_import_quartiers_creates_then_updates() -> None:
    report = import_quartiers(CSV)
    assert (report.created, report.updated, report.errors) == (3, 0, [])
    lazaret = Quartier.objects.get(name="Lazaret")
    assert lazaret.slug == "lazaret" and lazaret.boundary is not None
    assert lazaret.state == Quartier.State.CONSTITUTION
    assert Commune.objects.filter(name="Tillabéri", region__name="Tillabéri").exists()
    again = import_quartiers(CSV.replace("13.525;2.09", "13.526;2.09"))
    assert (again.created, again.updated, again.unchanged) == (0, 1, 2)
    assert AuditLog.objects.filter(action="quartier.import").count() == 2
    make_quartier("Centre", 13.0, 2.0, commune="Niamey II", slug="centre-niamey-ii")
    assert Quartier.objects.filter(name="Centre").count() == 2


def test_b21_import_is_all_or_nothing_and_reports_each_line() -> None:
    bad = (
        CSV
        + "Niamey;Niamey I;Inversé;2.09;13.52;\n"
        + 'Niamey;Niamey I;Forme;13.5;2.1;{"type": "Point", "coordinates": [2, 13]}\n'
        + ";;;;;\n"
    )
    report = import_quartiers(bad)
    assert len(report.errors) == 2
    assert "Ligne 5" in report.errors[0] and "inversées" in report.errors[0]
    assert "Ligne 6" in report.errors[1] and "GeoJSON" in report.errors[1]
    assert not Quartier.objects.exists()
    assert import_quartiers("nom,lat\nA,1\n").errors == [
        "Colonnes manquantes : region, commune, quartier, latitude, longitude."
    ]
    dry = import_quartiers(CSV, dry_run=True)
    assert dry.created == 3 and not Quartier.objects.exists()
    reserved = import_quartiers(
        "region,commune,quartier,latitude,longitude\nNiamey,Niamey I,Map,13.5,2.1\n"
    )
    assert reserved.created == 1 and Quartier.objects.get(name="Map").slug == "map-niamey-i"


def test_b21_import_command(tmp_path: Any) -> None:
    path = tmp_path / "quartiers.csv"
    path.write_text(CSV, encoding="utf-8-sig")
    out = StringIO()
    call_command("import_quartiers", str(path), "--dry-run", stdout=out)
    assert "3 quartier(s) seraient créés" in out.getvalue()
    call_command("import_quartiers", str(path), stdout=StringIO())
    assert Quartier.objects.count() == 3
    path.write_text(
        "region,commune,quartier,latitude,longitude\nNiamey,Niamey I,X,0,0\n", encoding="utf-8"
    )
    with pytest.raises(CommandError, match="aucun quartier"):
        call_command("import_quartiers", str(path), stdout=StringIO(), stderr=StringIO())
    with pytest.raises(CommandError, match="introuvable"):
        call_command("import_quartiers", str(tmp_path / "absent.csv"))
