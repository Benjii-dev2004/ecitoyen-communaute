from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import Field

from apps.communities.schemas import MembershipOut
from apps.core.schemas import ApiSchema
from apps.geo.schemas import QuartierRef
from apps.users.services import Profile

LocaleCode = Literal["fr", "ha", "dje"]
SensitiveAction = Literal["EXPENSE_DECISION", "ALLOCATION_DECISION", "ROLE_CHANGE"]


def _code_field() -> str:
    return Field(pattern=r"^[0-9]{6}$", description="Code à 6 chiffres reçu par SMS.")  # type: ignore[no-any-return]


def _phone_field() -> str:
    return Field(min_length=8, max_length=24, description="Numéro du Niger ou international (+…).")  # type: ignore[no-any-return]


class OtpRequestIn(ApiSchema):
    phone: str = _phone_field()
    locale: LocaleCode | None = Field(None, description="Langue du SMS pour un nouveau numéro.")


class CodeSentOut(ApiSchema):
    phone_masked: str
    expires_in: int = Field(description="Durée de validité du code, en secondes.")


class OtpVerifyIn(ApiSchema):
    phone: str = _phone_field()
    code: str = _code_field()
    locale: LocaleCode | None = Field(None, description="Langue du compte s'il est créé.")


class BadgeOut(ApiSchema):
    code: str
    name: str
    icon: str
    awarded_at: datetime


class MeOut(ApiSchema):
    id: UUID
    phone: str
    full_name: str
    locale: LocaleCode
    avatar_url: str | None
    platform_role: Literal["CITIZEN", "MODERATOR", "ADMIN", "PARTNER"]
    status: Literal["ACTIVE", "SUSPENDED", "DELETED"]
    points: int
    badges: list[BadgeOut]
    quartier: QuartierRef | None
    local_role: Literal["MEMBER", "ANIMATOR", "TREASURER"] | None
    membership: MembershipOut | None
    followed_quartiers: list[QuartierRef]
    is_profile_complete: bool
    date_joined: datetime

    @classmethod
    def from_profile(cls, profile: Profile) -> "MeOut":
        user, membership = profile.user, profile.membership
        quartier = None
        if membership is not None:
            quartier = QuartierRef(
                id=membership.quartier.id,
                slug=membership.quartier.slug,
                name=membership.quartier.name,
            )
        return cls(
            id=user.id,
            phone=user.phone,
            full_name=user.full_name,
            locale=user.locale,  # type: ignore[arg-type]
            avatar_url=None,  # L'envoi de la photo arrive avec les médias (étape 7).
            platform_role=user.platform_role,  # type: ignore[arg-type]
            status=user.status,  # type: ignore[arg-type]
            points=user.points,
            badges=[
                BadgeOut(code=code, name=name, icon=icon, awarded_at=awarded_at)
                for code, name, icon, awarded_at in profile.badges
            ],
            quartier=quartier,
            local_role=membership.role if membership else None,  # type: ignore[arg-type]
            membership=MembershipOut.of(membership) if membership else None,
            followed_quartiers=[
                QuartierRef(id=q.id, slug=q.slug, name=q.name) for q in profile.followed
            ],
            is_profile_complete=bool(user.full_name.strip()),
            date_joined=user.date_joined,
        )


class SessionOut(ApiSchema):
    access_token: str
    expires_in: int = Field(description="Durée de validité du jeton d'accès, en secondes.")
    user: MeOut


class LoginOut(SessionOut):
    is_new_user: bool


class MeUpdateIn(ApiSchema):
    full_name: str | None = Field(None, min_length=2, max_length=120)
    locale: LocaleCode | None = None


class ActionOtpRequestIn(ApiSchema):
    action: SensitiveAction
    target_id: UUID


class ActionOtpVerifyIn(ActionOtpRequestIn):
    code: str = _code_field()


class ActionTokenOut(ApiSchema):
    action_token: str
    expires_in: int
