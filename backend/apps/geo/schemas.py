from datetime import date, datetime
from typing import Literal
from uuid import UUID

from pydantic import Field

from apps.core.schemas import ApiSchema
from apps.geo.models import Commune, Quartier, Region
from apps.geo.services import Located, QuartierPage, score_level

QuartierState = Literal["CONSTITUTION", "OPEN"]


class QuartierRef(ApiSchema):
    id: UUID
    slug: str
    name: str


class LatLng(ApiSchema):
    lat: float
    lng: float


class RegionOut(ApiSchema):
    id: UUID
    name: str
    code: str

    @classmethod
    def of(cls, region: Region) -> "RegionOut":
        return cls(id=region.id, name=region.name, code=region.code)


class CommuneOut(ApiSchema):
    id: UUID
    name: str
    region_id: UUID
    region_name: str
    quartier_count: int

    @classmethod
    def of(cls, commune: Commune) -> "CommuneOut":
        return cls(
            id=commune.id,
            name=commune.name,
            region_id=commune.region_id,
            region_name=commune.region.name,
            quartier_count=getattr(commune, "quartier_count", 0),
        )


class QuartierSummary(ApiSchema):
    id: UUID
    slug: str
    name: str
    commune_id: UUID
    commune_name: str
    state: QuartierState
    is_frozen: bool
    member_count: int
    center: LatLng | None

    @classmethod
    def of(cls, quartier: Quartier) -> "QuartierSummary":
        center = quartier.center
        return cls(
            id=quartier.id,
            slug=quartier.slug,
            name=quartier.name,
            commune_id=quartier.commune_id,
            commune_name=quartier.commune.name,
            state=quartier.state,  # type: ignore[arg-type]
            is_frozen=quartier.is_frozen,
            member_count=getattr(quartier, "member_count", 0),
            center=LatLng(lat=center.y, lng=center.x) if center else None,
        )


class QuartierList(ApiSchema):
    items: list[QuartierSummary]
    next_cursor: str | None


class LocateOut(ApiSchema):
    match: Literal["POLYGON", "NEAREST", "COMMUNE", "NONE"] = Field(
        description="POLYGON : dans les limites ; NEAREST : centre à moins de 1,5 km ; "
        "COMMUNE : liste de la commune la plus proche ; NONE : aucun quartier à proximité."
    )
    quartier: QuartierSummary | None
    distance_m: int | None
    commune_id: UUID | None
    commune_name: str | None
    candidates: list[QuartierSummary]

    @classmethod
    def of(cls, located: Located) -> "LocateOut":
        return cls(
            match=located.match,  # type: ignore[arg-type]
            quartier=QuartierSummary.of(located.quartier) if located.quartier else None,
            distance_m=located.distance_m,
            commune_id=located.commune.id if located.commune else None,
            commune_name=located.commune.name if located.commune else None,
            candidates=[QuartierSummary.of(q) for q in located.candidates],
        )


class TeamMemberOut(ApiSchema):
    full_name: str
    role: Literal["ANIMATOR", "TREASURER"]
    role_until: date | None


class ScoreOut(ApiSchema):
    season_name: str
    total: float
    eligible: bool
    rank_national: int | None
    rank_commune: int | None
    is_final: bool
    level: int | None = Field(description="Palier de couleur de 1 (rouge) à 5 (vert).")


class QuartierDetail(ApiSchema):
    id: UUID
    slug: str
    name: str
    description: str
    commune_id: UUID
    commune_name: str
    region_name: str
    state: QuartierState
    accepts_donations: bool
    is_frozen: bool
    frozen_reason: str
    frozen_at: datetime | None
    center: LatLng | None
    population_estimate: int | None
    member_count: int
    verified_member_count: int
    follower_count: int
    fund_balance: int = Field(description="Solde du coffre en FCFA, calculé sur le registre.")
    score: ScoreOut | None
    team: list[TeamMemberOut]

    @classmethod
    def of(cls, page: QuartierPage) -> "QuartierDetail":
        quartier, score = page.quartier, page.score
        center = quartier.center
        return cls(
            id=quartier.id,
            slug=quartier.slug,
            name=quartier.name,
            description=quartier.description,
            commune_id=quartier.commune_id,
            commune_name=quartier.commune.name,
            region_name=quartier.commune.region.name,
            state=quartier.state,  # type: ignore[arg-type]
            accepts_donations=quartier.state == Quartier.State.OPEN,
            is_frozen=quartier.is_frozen,
            frozen_reason=quartier.frozen_reason if quartier.is_frozen else "",
            frozen_at=quartier.frozen_at if quartier.is_frozen else None,
            center=LatLng(lat=center.y, lng=center.x) if center else None,
            population_estimate=quartier.population_estimate,
            member_count=page.member_count,
            verified_member_count=page.verified_count,
            follower_count=page.follower_count,
            fund_balance=page.fund_balance,
            score=ScoreOut(
                season_name=score.season.name,
                total=float(score.total),
                eligible=score.eligible,
                rank_national=score.rank_national,
                rank_commune=score.rank_commune,
                is_final=score.is_final,
                level=score_level(score),
            )
            if score is not None
            else None,
            team=[
                TeamMemberOut(
                    full_name=member.full_name,
                    role=member.role,  # type: ignore[arg-type]
                    role_until=member.role_until,
                )
                for member in page.team
            ],
        )


class MapQuartier(ApiSchema):
    id: UUID
    slug: str
    name: str
    commune: str
    state: QuartierState
    is_frozen: bool
    member_count: int
    center: LatLng | None
    polygons: list[list[list[list[float]]]] | None = Field(
        description="Limites simplifiées : polygones, anneaux, puis points [longitude, latitude]."
    )
    score_level: int | None
