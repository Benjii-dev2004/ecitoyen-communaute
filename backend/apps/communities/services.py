"""A8.2 — adhésion, changement de quartier, vérification de résidence et suivis.

RG-QRT-02 : 0 ou 1 quartier de résidence ; un changement par saison, qui fait perdre le rôle
local et le statut vérifié. RG-QRT-03 : vérification par GPS, par deux parrainages de membres
vérifiés du même quartier, ou par un modérateur. Chaque changement est inscrit à l'audit (B4.3).
"""

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo

from django.core.cache import cache
from django.db import transaction
from django.utils import formats, timezone
from django.utils.translation import gettext as _

from apps.audit import services as audit
from apps.communities.models import Follow, Membership, Vouch
from apps.core.errors import ApiError
from apps.core.ratelimit import hit
from apps.geo import services as geo
from apps.geo.models import Quartier
from apps.ranking.models import Season
from apps.users.models import User
from apps.users.phones import InvalidPhone, normalize_phone
from apps.users.services import ensure_can_write

NIAMEY = ZoneInfo("Africa/Niamey")
VOUCHES_NEEDED = 2
# Limite les essais de numéros : un parrainage ne doit pas servir à sonder qui habite où.
VOUCH_DAILY_LIMIT = 10


@dataclass(frozen=True)
class SeasonWindow:
    starts_at: datetime
    ends_at: datetime


@dataclass(frozen=True)
class VouchResult:
    vouchee_verified: bool
    vouches: int


def season_window(now: datetime | None = None) -> SeasonWindow:
    """Saison en cours ; à défaut, le mois civil en heure de Niamey (CLA-01)."""
    now = now or timezone.now()
    season = Season.objects.filter(
        status=Season.Status.ACTIVE, starts_at__lte=now, ends_at__gt=now
    ).first()
    if season is not None:
        return SeasonWindow(season.starts_at, season.ends_at)
    local = now.astimezone(NIAMEY)
    start = local.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    end = (start + timedelta(days=32)).replace(day=1)
    return SeasonWindow(start, end)


def is_verified(membership: Membership) -> bool:
    return membership.verified_by != Membership.Verification.NONE


def membership_of(user: User) -> Membership | None:
    return Membership.objects.select_related("quartier__commune").filter(user=user).first()


def next_change_at(membership: Membership | None) -> datetime | None:
    """Date à partir de laquelle un nouveau changement est possible, s'il est bloqué."""
    if membership is None or membership.changed_at is None:
        return None
    window = season_window()
    if window.starts_at <= membership.changed_at < window.ends_at:
        return window.ends_at
    return None


def _snapshot(membership: Membership) -> dict[str, Any]:
    return {
        "quartier": str(membership.quartier_id),
        "role": membership.role,
        "verifiedBy": membership.verified_by,
    }


# --- Adhésion et changement (QRT-04, RG-QRT-02) ------------------------------------------------


def join(user: User, quartier_id: UUID) -> Membership:
    ensure_can_write(user)
    quartier = geo.get_visible(quartier_id)
    now = timezone.now()
    with transaction.atomic():
        # Verrou sur la personne : deux demandes simultanées ne créent pas deux adhésions.
        User.objects.select_for_update().filter(pk=user.pk).first()
        membership = Membership.objects.select_for_update().filter(user=user).first()
        if membership is None:
            membership = Membership.objects.create(user=user, quartier=quartier, joined_at=now)
            audit.record(
                "membership.join",
                "communities.Membership",
                str(membership.pk),
                actor_id=user.pk,
                after=_snapshot(membership),
            )
        elif membership.quartier_id != quartier.pk:
            blocked_until = next_change_at(membership)
            if blocked_until is not None:
                day = formats.date_format(blocked_until.astimezone(NIAMEY), "j F Y")
                raise ApiError(
                    "MEMBERSHIP_CHANGE_LIMIT",
                    _(
                        "Vous avez déjà changé de quartier cette saison. "
                        "Prochain changement possible le %(day)s."
                    )
                    % {"day": day},
                    409,
                )
            before = _snapshot(membership)
            membership.quartier = quartier
            membership.role = Membership.Role.MEMBER
            membership.role_until = None
            membership.verified_by = Membership.Verification.NONE
            membership.verified_at = None
            membership.joined_at = now
            membership.changed_at = now
            membership.save()
            audit.record(
                "membership.change",
                "communities.Membership",
                str(membership.pk),
                actor_id=user.pk,
                before=before,
                after=_snapshot(membership),
            )
    cache.delete(geo.MAP_CACHE_KEY)
    return Membership.objects.select_related("quartier__commune").get(pk=membership.pk)


def _mark_verified(membership: Membership, method: str, actor_id: UUID) -> None:
    before = _snapshot(membership)
    membership.verified_by = method
    membership.verified_at = timezone.now()
    membership.save(update_fields=["verified_by", "verified_at"])
    audit.record(
        "membership.verify",
        "communities.Membership",
        str(membership.pk),
        actor_id=actor_id,
        before=before,
        after=_snapshot(membership),
    )


def _member_or_error(user: User) -> Membership:
    membership = membership_of(user)
    if membership is None:
        raise ApiError("NOT_A_MEMBER", _("Rejoignez d’abord votre quartier de résidence."), 403)
    return membership


# --- Vérification de résidence (QRT-08, RG-QRT-03) ---------------------------------------------


def verify_by_gps(user: User, lat: float, lng: float) -> Membership:
    ensure_can_write(user)
    membership = _member_or_error(user)
    if is_verified(membership):
        return membership
    quartier = membership.quartier
    if quartier.boundary is None and quartier.center is None:
        raise ApiError(
            "RESIDENCE_NOT_CONFIRMED",
            _(
                "Ce quartier n’a pas encore de position sur la carte. "
                "Demandez à deux voisins vérifiés de vous parrainer."
            ),
            409,
        )
    inside, distance = geo.position_in_quartier(quartier, lat, lng)
    if not inside:
        message = _(
            "Votre position n’est pas dans le quartier. Refaites la vérification depuis chez vous, "
            "ou demandez à deux voisins vérifiés de vous parrainer."
        )
        if distance is not None:
            message = _(
                "Vous êtes à %(km)s km du centre du quartier. Refaites la vérification depuis "
                "chez vous, ou demandez à deux voisins vérifiés de vous parrainer."
            ) % {"km": formats.number_format(round(distance / 1000, 1), 1)}
        raise ApiError("RESIDENCE_NOT_CONFIRMED", message, 409)
    with transaction.atomic():
        locked = Membership.objects.select_for_update().get(pk=membership.pk)
        if not is_verified(locked):
            _mark_verified(locked, Membership.Verification.GPS, user.pk)
    return Membership.objects.select_related("quartier__commune").get(pk=membership.pk)


def vouch(voucher: User, raw_phone: str) -> VouchResult:
    """Un membre vérifié parraine un voisin de son quartier ; deux parrainages le vérifient."""
    ensure_can_write(voucher)
    sponsor = _member_or_error(voucher)
    if not is_verified(sponsor):
        raise ApiError(
            "FORBIDDEN", _("Seul un membre vérifié de son quartier peut parrainer un voisin."), 403
        )
    limit = hit("vouch", str(voucher.pk), VOUCH_DAILY_LIMIT, 86_400)
    if not limit.allowed:
        raise ApiError(
            "RATE_LIMITED",
            _("Trop de parrainages aujourd’hui. Réessayez demain."),
            429,
            headers={"Retry-After": str(limit.retry_after)},
        )
    try:
        phone = normalize_phone(raw_phone)
    except InvalidPhone:
        raise ApiError(
            "VALIDATION_ERROR",
            _("Ce numéro n’est pas valide."),
            422,
            [{"field": "phone", "code": "phone_invalid"}],
        ) from None
    quartier = sponsor.quartier
    with transaction.atomic():
        target = (
            Membership.objects.select_for_update()
            .select_related("user")
            .filter(user__phone=phone, quartier=quartier)
            .exclude(user=voucher)
            .first()
        )
        if target is None:
            raise ApiError(
                "VOUCHEE_NOT_FOUND",
                _("Ce numéro ne correspond à aucun autre membre de votre quartier."),
                404,
            )
        if is_verified(target):
            raise ApiError("ALREADY_VERIFIED", _("Ce voisin est déjà vérifié."), 409)
        existing = Vouch.objects.filter(voucher=voucher, vouchee=target.user).first()
        if existing is not None and existing.quartier_id == quartier.pk:
            raise ApiError("ALREADY_VOUCHED", _("Vous avez déjà parrainé ce voisin."), 409)
        if existing is not None:
            # Parrainage donné pour un ancien quartier : il vaut désormais pour celui-ci.
            existing.quartier = quartier
            existing.created_at = timezone.now()
            existing.save(update_fields=["quartier", "created_at"])
        else:
            Vouch.objects.create(voucher=voucher, vouchee=target.user, quartier=quartier)
        count = (
            Vouch.objects.filter(
                vouchee=target.user,
                quartier=quartier,
                voucher__membership__quartier=quartier,
            )
            .exclude(voucher__membership__verified_by=Membership.Verification.NONE)
            .count()
        )
        if count >= VOUCHES_NEEDED:
            _mark_verified(target, Membership.Verification.VOUCHES, voucher.pk)
    return VouchResult(vouchee_verified=count >= VOUCHES_NEEDED, vouches=count)


# --- Suivis (QRT-05) ---------------------------------------------------------------------------


def follow(user: User, quartier_id: UUID) -> int:
    ensure_can_write(user)
    quartier = geo.get_visible(quartier_id)
    Follow.objects.get_or_create(user=user, quartier=quartier)
    return Follow.objects.filter(quartier=quartier).count()


def unfollow(user: User, quartier_id: UUID) -> int:
    ensure_can_write(user)
    quartier = geo.get_visible(quartier_id)
    Follow.objects.filter(user=user, quartier=quartier).delete()
    return Follow.objects.filter(quartier=quartier).count()


def followed(user: User) -> list[Quartier]:
    return list(
        Quartier.objects.filter(followers__user=user, is_active=True)
        .select_related("commune")
        .order_by("name")
    )
