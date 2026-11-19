"""A8.2 — référentiel, recherche et détection des quartiers ; états ouvert et gelé (RG-QRT-04/05).

Positions en WGS84 (type géographie de PostGIS) : les distances sont en mètres.
"""

from dataclasses import dataclass, field
from typing import Any
from uuid import UUID

from django.contrib.gis.db.models.functions import Distance
from django.contrib.gis.geos import MultiPolygon, Point, Polygon
from django.core.cache import cache
from django.db import transaction
from django.db.models import Count, Q, QuerySet
from django.utils import timezone
from django.utils.translation import gettext as _

from apps.audit import services as audit
from apps.communities.models import Membership
from apps.core.errors import ApiError
from apps.core.pagination import CursorPage, paginate
from apps.geo.models import Commune, Quartier, Region
from apps.ledger import services as ledger
from apps.ledger.models import LedgerAccount
from apps.ranking.models import QuartierScore, Season

# RG-QRT-01 et RG-QRT-03 : rayon autour du centre quand la position n'est pas dans un polygone.
NEAR_CENTER_METERS = 1500
# Au-delà, proposer « la liste de la commune » n'a pas de sens (diaspora, voyage) : DEC-058.
COMMUNE_FALLBACK_METERS = 20_000
MAP_CACHE_KEY = "geo:quartiers-map:v1"
MAP_CACHE_SECONDS = 60
# Tolérance de simplification des limites pour la carte (environ 20 m).
MAP_SIMPLIFY_DEGREES = 0.0002
# RG-ROL-02 et RG-QRT-04 : rôles minimum pour ouvrir un quartier.
MIN_ANIMATORS = 1
MIN_TREASURERS = 2
# Adresses déjà prises par l'API : un quartier ne peut pas s'appeler ainsi.
RESERVED_SLUGS = frozenset({"locate", "map"})


@dataclass(frozen=True)
class Located:
    """Résultat de la détection : polygone, centre proche, liste de la commune, ou rien."""

    match: str
    quartier: Quartier | None = None
    distance_m: int | None = None
    commune: Commune | None = None
    candidates: list[Quartier] = field(default_factory=list)


@dataclass(frozen=True)
class TeamMember:
    full_name: str
    role: str
    role_until: Any


@dataclass(frozen=True)
class QuartierPage:
    quartier: Quartier
    member_count: int
    verified_count: int
    follower_count: int
    fund_balance: int
    score: QuartierScore | None
    team: list[TeamMember]


def visible_quartiers() -> QuerySet[Quartier]:
    return Quartier.objects.filter(is_active=True)


def not_found() -> ApiError:
    return ApiError("NOT_FOUND", _("Ce quartier est introuvable."), 404)


def get_visible(quartier_id: UUID) -> Quartier:
    quartier = visible_quartiers().select_related("commune__region").filter(pk=quartier_id).first()
    if quartier is None:
        raise not_found()
    return quartier


def point(lat: float, lng: float) -> Point:
    if not (-90 <= lat <= 90 and -180 <= lng <= 180):
        raise ApiError(
            "VALIDATION_ERROR",
            _("Position invalide."),
            422,
            [{"field": "lat", "code": "out_of_range"}],
        )
    return Point(lng, lat, srid=4326)


# --- Référentiel et recherche (QRT-01, QRT-02) -------------------------------------------------


def regions() -> list[Region]:
    return list(Region.objects.order_by("name"))


def communes(region_id: UUID | None) -> list[Commune]:
    queryset = Commune.objects.select_related("region").annotate(
        quartier_count=Count("quartiers", filter=Q(quartiers__is_active=True))
    )
    if region_id is not None:
        queryset = queryset.filter(region_id=region_id)
    return list(queryset.order_by("region__name", "name"))


def with_counts(queryset: QuerySet[Quartier]) -> QuerySet[Quartier]:
    return queryset.select_related("commune__region").annotate(member_count=Count("members"))


def search(
    text: str | None, commune_id: UUID | None, cursor: str | None, limit: int | None
) -> CursorPage[Quartier]:
    """Recherche sans accents ni casse, par nom du quartier ou de la commune."""
    queryset = visible_quartiers()
    if commune_id is not None:
        queryset = queryset.filter(commune_id=commune_id)
    words = (text or "").split()
    for word in words:
        queryset = queryset.filter(
            Q(name__unaccent__icontains=word) | Q(commune__name__unaccent__icontains=word)
        )
    return paginate(with_counts(queryset), ("name", "id"), cursor, limit)


# --- Détection (QRT-03, RG-QRT-01) -------------------------------------------------------------


def locate(lat: float, lng: float) -> Located:
    position = point(lat, lng)
    inside = with_counts(visible_quartiers().filter(boundary__intersects=position)).first()
    if inside is not None:
        return Located("POLYGON", inside, 0, inside.commune)
    nearest = (
        with_counts(visible_quartiers().filter(center__isnull=False))
        .annotate(distance=Distance("center", position))
        .order_by("distance")
        .first()
    )
    if nearest is None:
        return Located("NONE")
    meters = int(nearest.distance.m)
    if meters <= NEAR_CENTER_METERS:
        return Located("NEAREST", nearest, meters, nearest.commune)
    if meters > COMMUNE_FALLBACK_METERS:
        return Located("NONE")
    candidates = list(
        with_counts(visible_quartiers().filter(commune=nearest.commune)).order_by("name")[:50]
    )
    return Located("COMMUNE", None, None, nearest.commune, candidates)


def position_in_quartier(quartier: Quartier, lat: float, lng: float) -> tuple[bool, int | None]:
    """RG-QRT-03 : dans le polygone, ou à moins de 1,5 km du centre s'il n'y a pas de polygone.

    Renvoie (dans le quartier, distance au centre en mètres si elle est connue).
    """
    position = point(lat, lng)
    distance = None
    if quartier.center is not None:
        row = (
            Quartier.objects.filter(pk=quartier.pk)
            .annotate(distance=Distance("center", position))
            .values_list("distance", flat=True)
            .first()
        )
        distance = int(row.m) if row is not None else None
    if quartier.boundary is not None:
        inside = Quartier.objects.filter(pk=quartier.pk, boundary__intersects=position).exists()
        return inside, distance
    return distance is not None and distance <= NEAR_CENTER_METERS, distance


# --- Page quartier et carte (QRT-06, QRT-07) ---------------------------------------------------


def current_score(quartier: Quartier) -> QuartierScore | None:
    season = Season.objects.filter(status=Season.Status.ACTIVE).first()
    if season is None:
        return None
    return (
        QuartierScore.objects.select_related("season")
        .filter(season=season, quartier=quartier)
        .first()
    )


def fund_balance(quartier: Quartier) -> int:
    account = LedgerAccount.objects.filter(
        type=LedgerAccount.Type.QUARTIER_COFFRE, quartier=quartier
    ).first()
    return ledger.balance_of(account) if account is not None else 0


def team(quartier: Quartier) -> list[TeamMember]:
    """RG-ROL-05 : animateurs et trésoriers sont publics (nom et rôle, jamais le numéro)."""
    rows = (
        Membership.objects.filter(
            quartier=quartier, role__in=[Membership.Role.ANIMATOR, Membership.Role.TREASURER]
        )
        .select_related("user")
        .order_by("role", "user__full_name")
    )
    return [TeamMember(row.user.full_name, row.role, row.role_until) for row in rows]


def page(slug: str) -> QuartierPage:
    quartier = visible_quartiers().select_related("commune__region").filter(slug=slug).first()
    if quartier is None:
        raise not_found()
    counts = Membership.objects.filter(quartier=quartier).aggregate(
        members=Count("id"),
        verified=Count("id", filter=~Q(verified_by=Membership.Verification.NONE)),
    )
    return QuartierPage(
        quartier=quartier,
        member_count=counts["members"],
        verified_count=counts["verified"],
        follower_count=quartier.followers.count(),
        fund_balance=fund_balance(quartier),
        score=current_score(quartier),
        team=team(quartier),
    )


def score_level(score: QuartierScore | None) -> int | None:
    """Cinq paliers de couleur sur la carte (A11.1) ; aucun pour un quartier non classé."""
    if score is None or not score.eligible:
        return None
    return 1 + min(4, int(score.total // 200))


def _rings(geometry: MultiPolygon | Polygon | None) -> list[list[list[list[float]]]] | None:
    if geometry is None:
        return None
    simplified = geometry.simplify(MAP_SIMPLIFY_DEGREES, preserve_topology=True)
    polygons = list(simplified) if isinstance(simplified, MultiPolygon) else [simplified]
    return [
        [[[round(x, 6), round(y, 6)] for x, y in ring.coords] for ring in polygon]
        for polygon in polygons
        if isinstance(polygon, Polygon)
    ]


def map_features() -> list[dict[str, Any]]:
    """Quartiers de la carte, limites simplifiées ; en cache 60 s (B14)."""

    def build() -> list[dict[str, Any]]:
        season = Season.objects.filter(status=Season.Status.ACTIVE).first()
        scores = {}
        if season is not None:
            scores = {s.quartier_id: s for s in QuartierScore.objects.filter(season=season)}
        features = []
        for quartier in with_counts(visible_quartiers()).order_by("name"):
            center = quartier.center
            features.append(
                {
                    "id": quartier.id,
                    "slug": quartier.slug,
                    "name": quartier.name,
                    "commune": quartier.commune.name,
                    "state": quartier.state,
                    "is_frozen": quartier.is_frozen,
                    "member_count": quartier.member_count,  # type: ignore[attr-defined]
                    "center": {"lat": center.y, "lng": center.x} if center else None,
                    "polygons": _rings(quartier.boundary),
                    "score_level": score_level(scores.get(quartier.id)),
                }
            )
        return features

    cached = cache.get_or_set(MAP_CACHE_KEY, build, MAP_CACHE_SECONDS)
    return list(cached or [])


# --- États (RG-QRT-04, RG-QRT-05) --------------------------------------------------------------


def ensure_accepts_donations(quartier: Quartier) -> None:
    """CA-QRT-03 — à appeler par la création d'un don (étape 6)."""
    if quartier.state != Quartier.State.OPEN:
        raise ApiError(
            "QUARTIER_NOT_OPEN",
            _(
                "Ce quartier est encore en constitution : il recevra des dons quand il aura un "
                "animateur et deux trésoriers. Vous pouvez déjà le rejoindre ou le suivre."
            ),
            409,
        )


def ensure_expenses_allowed(quartier: Quartier) -> None:
    """RG-QRT-05 — un coffre gelé accepte les dons mais bloque les dépenses (étape 11)."""
    if quartier.is_frozen:
        raise ApiError(
            "QUARTIER_FROZEN",
            _(
                "Le coffre de ce quartier est gelé pendant une vérification : "
                "aucune dépense n’est possible."
            ),
            409,
        )


def open_quartier(quartier: Quartier, actor_id: UUID) -> Quartier:
    """QRT-10 — ouverture par un modérateur, si 1 animateur et 2 trésoriers sont en place."""
    with transaction.atomic():
        quartier = Quartier.objects.select_for_update().get(pk=quartier.pk)
        if quartier.state == Quartier.State.OPEN:
            return quartier
        roles = Membership.objects.filter(quartier=quartier).aggregate(
            animators=Count("id", filter=Q(role=Membership.Role.ANIMATOR)),
            treasurers=Count("id", filter=Q(role=Membership.Role.TREASURER)),
        )
        if roles["animators"] < MIN_ANIMATORS or roles["treasurers"] < MIN_TREASURERS:
            raise ApiError(
                "QUARTIER_ROLES_MISSING",
                _("Il faut au moins un animateur et deux trésoriers pour ouvrir ce quartier."),
                409,
            )
        quartier.state = Quartier.State.OPEN
        quartier.save(update_fields=["state", "updated_at"])
        ledger.open_account(
            LedgerAccount.Type.QUARTIER_COFFRE, f"Coffre — {quartier.name}", quartier_id=quartier.pk
        )
        audit.record(
            "quartier.open",
            "geo.Quartier",
            str(quartier.pk),
            actor_id=actor_id,
            before={"state": Quartier.State.CONSTITUTION},
            after={"state": Quartier.State.OPEN},
        )
    cache.delete(MAP_CACHE_KEY)
    return quartier


def set_frozen(quartier: Quartier, actor_id: UUID, frozen: bool, reason: str = "") -> Quartier:
    """RG-QRT-05 — gel (avec motif public) ou dégel par un modérateur, inscrit à l'audit."""
    reason = reason.strip()
    if frozen and not reason:
        raise ApiError("VALIDATION_ERROR", _("Indiquez le motif du gel."), 422)
    with transaction.atomic():
        quartier = Quartier.objects.select_for_update().get(pk=quartier.pk)
        if quartier.is_frozen == frozen:
            return quartier
        before = {"isFrozen": quartier.is_frozen, "reason": quartier.frozen_reason}
        quartier.is_frozen = frozen
        quartier.frozen_reason = reason if frozen else ""
        quartier.frozen_at = timezone.now() if frozen else None
        quartier.save(update_fields=["is_frozen", "frozen_reason", "frozen_at", "updated_at"])
        audit.record(
            "quartier.freeze" if frozen else "quartier.unfreeze",
            "geo.Quartier",
            str(quartier.pk),
            actor_id=actor_id,
            before=before,
            after={"isFrozen": frozen, "reason": quartier.frozen_reason},
        )
    cache.delete(MAP_CACHE_KEY)
    return quartier
