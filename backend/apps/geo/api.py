"""Routes publiques de géographie (B10). Aucune donnée personnelle : ni numéro, ni nom de membre."""

from uuid import UUID

from django.http import HttpRequest
from ninja import Query, Router
from pydantic import Field

from apps.core.schemas import ApiSchema, ErrorResponse
from apps.geo import services
from apps.geo.schemas import (
    CommuneOut,
    LocateOut,
    MapQuartier,
    QuartierDetail,
    QuartierList,
    QuartierSummary,
    RegionOut,
    TeamMemberOut,
)

router = Router(tags=["Quartiers"])


class SearchQuery(ApiSchema):
    q: str | None = Field(None, max_length=80, description="Nom du quartier ou de la commune.")
    commune_id: UUID | None = None
    cursor: str | None = Field(None, max_length=400)
    limit: int | None = Field(None, ge=1, le=100)


class CommuneQuery(ApiSchema):
    region_id: UUID | None = None


class LocateQuery(ApiSchema):
    lat: float = Field(ge=-90, le=90)
    lng: float = Field(ge=-180, le=180)


@router.get(
    "/regions", response=list[RegionOut], by_alias=True, auth=None, operation_id="listRegions"
)
def list_regions(request: HttpRequest) -> list[RegionOut]:
    """QRT-01 — régions."""
    return [RegionOut.of(region) for region in services.regions()]


@router.get(
    "/communes", response=list[CommuneOut], by_alias=True, auth=None, operation_id="listCommunes"
)
def list_communes(request: HttpRequest, filters: Query[CommuneQuery]) -> list[CommuneOut]:
    """QRT-01 — communes, avec le nombre de quartiers visibles."""
    return [CommuneOut.of(commune) for commune in services.communes(filters.region_id)]


@router.get(
    "/quartiers",
    response={200: QuartierList, 422: ErrorResponse},
    by_alias=True,
    auth=None,
    operation_id="listQuartiers",
)
def list_quartiers(request: HttpRequest, filters: Query[SearchQuery]) -> QuartierList:
    """QRT-02 — recherche par nom (sans accents) ou par commune, pagination par curseur."""
    page = services.search(filters.q, filters.commune_id, filters.cursor, filters.limit)
    return QuartierList(
        items=[QuartierSummary.of(q) for q in page.items], next_cursor=page.next_cursor
    )


@router.get(
    "/quartiers/locate",
    response={200: LocateOut, 422: ErrorResponse},
    by_alias=True,
    auth=None,
    operation_id="locateQuartier",
)
def locate(request: HttpRequest, position: Query[LocateQuery]) -> LocateOut:
    """QRT-03, RG-QRT-01 — quartier proposé pour une position (jamais enregistrée)."""
    return LocateOut.of(services.locate(position.lat, position.lng))


@router.get(
    "/quartiers/map",
    response=list[MapQuartier],
    by_alias=True,
    auth=None,
    operation_id="getQuartiersMap",
)
def quartiers_map(request: HttpRequest) -> list[MapQuartier]:
    """QRT-07 — quartiers de la carte, colorés selon leur score (cache 60 s)."""
    return [MapQuartier(**feature) for feature in services.map_features()]


@router.get(
    "/quartiers/{slug}",
    response={200: QuartierDetail, 404: ErrorResponse},
    by_alias=True,
    auth=None,
    operation_id="getQuartier",
)
def get_quartier(request: HttpRequest, slug: str) -> QuartierDetail:
    """QRT-06 — page quartier : coffre, membres (nombre seulement), équipe, état, score."""
    return QuartierDetail.of(services.page(slug))


@router.get(
    "/quartiers/{quartier_id}/team",
    response={200: list[TeamMemberOut], 404: ErrorResponse},
    by_alias=True,
    auth=None,
    operation_id="getQuartierTeam",
)
def quartier_team(request: HttpRequest, quartier_id: UUID) -> list[TeamMemberOut]:
    """RG-ROL-05 — animateurs et trésoriers ; les simples membres ne sont jamais nommés."""
    return [
        TeamMemberOut(
            full_name=member.full_name,
            role=member.role,  # type: ignore[arg-type]
            role_until=member.role_until,
        )
        for member in services.team(services.get_visible(quartier_id))
    ]
