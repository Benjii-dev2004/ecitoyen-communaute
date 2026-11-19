from datetime import datetime
from typing import Literal

from pydantic import Field

from apps.communities.models import Membership
from apps.communities.services import is_verified, next_change_at
from apps.core.schemas import ApiSchema
from apps.geo.schemas import QuartierRef


class MembershipOut(ApiSchema):
    quartier: QuartierRef
    role: Literal["MEMBER", "ANIMATOR", "TREASURER"]
    is_verified: bool
    verified_by: Literal["NONE", "GPS", "VOUCHES", "MODERATOR"]
    joined_at: datetime
    next_change_at: datetime | None = Field(
        description="Rempli si un changement de quartier est déjà fait cette saison (RG-QRT-02)."
    )

    @classmethod
    def of(cls, membership: Membership) -> "MembershipOut":
        quartier = membership.quartier
        return cls(
            quartier=QuartierRef(id=quartier.id, slug=quartier.slug, name=quartier.name),
            role=membership.role,  # type: ignore[arg-type]
            is_verified=is_verified(membership),
            verified_by=membership.verified_by,  # type: ignore[arg-type]
            joined_at=membership.joined_at,
            next_change_at=next_change_at(membership),
        )


class PositionIn(ApiSchema):
    lat: float = Field(ge=-90, le=90)
    lng: float = Field(ge=-180, le=180)


class VouchIn(ApiSchema):
    phone: str = Field(min_length=8, max_length=24, description="Numéro du voisin à parrainer.")


class VouchOut(ApiSchema):
    vouchee_verified: bool
    vouches: int = Field(description="Parrainages valables reçus par ce voisin (2 suffisent).")


class FollowOut(ApiSchema):
    following: bool
    follower_count: int
