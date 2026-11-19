"""A8.1 et B7 — connexion par OTP, sessions avec rotation, jetons d'action et profil.

Toute la logique d'authentification vit ici ; les routes restent fines. Les erreurs attendues
sont des `ApiError` au code stable (B10). Aucun code, jeton ni numéro complet n'est journalisé.
"""

import ipaddress
import logging
from dataclasses import dataclass
from datetime import datetime, timedelta
from math import ceil
from uuid import UUID, uuid4

from django.db import connection, transaction
from django.utils import timezone
from django.utils.translation import gettext as _
from django.utils.translation import ngettext

from apps.communities.models import Membership
from apps.core.errors import ApiError
from apps.core.models import Locale
from apps.core.ratelimit import hit
from apps.geo.models import Quartier
from apps.notifications.services import queue_otp_sms
from apps.users import otp as otp_codes
from apps.users import tokens
from apps.users.models import AuthSession, OtpCode, User
from apps.users.phones import InvalidPhone, mask_phone, normalize_phone

logger = logging.getLogger(__name__)

# RG-AUTH-03 : 3 SMS par numéro par 15 minutes ; 10 demandes par adresse IP par heure.
PHONE_SEND_LIMIT = 3
PHONE_SEND_WINDOW = timedelta(minutes=15)
IP_REQUEST_LIMIT = 10
IP_REQUEST_WINDOW_SECONDS = 3600
# Espace de verrous consultatifs propre aux envois de code (le registre utilise 7_221_004_311).
_OTP_LOCK_NAMESPACE = 72_210_043

SENSITIVE_ACTIONS = ("EXPENSE_DECISION", "ALLOCATION_DECISION", "ROLE_CHANGE")


@dataclass(frozen=True)
class CodeSent:
    phone_masked: str
    expires_in: int


@dataclass(frozen=True)
class SessionTokens:
    user: User
    access_token: str
    refresh_token: str
    expires_in: int


@dataclass(frozen=True)
class Login:
    tokens: SessionTokens
    is_new_user: bool


@dataclass(frozen=True)
class Profile:
    user: User
    membership: Membership | None
    badges: list[tuple[str, str, str, datetime]]
    followed: list[Quartier]


# --- Erreurs (B10) -----------------------------------------------------------------------------


def _not_authenticated() -> ApiError:
    return ApiError("NOT_AUTHENTICATED", _("Votre session a expiré. Reconnectez-vous."), 401)


def _rate_limited(seconds: int) -> ApiError:
    minutes = max(1, ceil(seconds / 60))
    message = ngettext(
        "Trop de demandes. Réessayez dans %(minutes)d minute.",
        "Trop de demandes. Réessayez dans %(minutes)d minutes.",
        minutes,
    ) % {"minutes": minutes}
    return ApiError("RATE_LIMITED", message, 429, headers={"Retry-After": str(seconds)})


def _invalid_phone() -> ApiError:
    return ApiError(
        "VALIDATION_ERROR",
        _("Ce numéro n’est pas valide. Hors du Niger, commencez par l’indicatif du pays (+…)."),
        422,
        [{"field": "phone", "code": "phone_invalid"}],
    )


def ensure_can_write(user: User) -> None:
    """RG-AUTH-06 — un compte suspendu consulte mais n'agit pas, et on lui explique pourquoi."""
    if user.status != User.Status.ACTIVE:
        raise ApiError(
            "ACCOUNT_SUSPENDED",
            _(
                "Votre compte est suspendu : vous pouvez consulter l’application, mais pas agir. "
                "Contactez l’équipe eCitoyen pour en savoir plus."
            ),
            403,
        )


# --- Codes à usage unique (RG-AUTH-02 à 04) ----------------------------------------------------


def _phone_or_error(raw: str) -> str:
    try:
        return normalize_phone(raw)
    except InvalidPhone:
        raise _invalid_phone() from None


def _locale(value: str | None) -> str:
    return value if value in Locale.values else Locale.FR


def _ip_or_none(value: str) -> str | None:
    try:
        return str(ipaddress.ip_address(value))
    except ValueError:
        return None


def _check_send_limits(phone: str, ip: str) -> None:
    """À appeler dans une transaction, après le verrou du numéro (envois simultanés)."""
    by_ip = hit("otp-ip", ip, IP_REQUEST_LIMIT, IP_REQUEST_WINDOW_SECONDS)
    if not by_ip.allowed:
        raise _rate_limited(by_ip.retry_after)
    now = timezone.now()
    recent = list(
        OtpCode.objects.filter(phone=phone, created_at__gte=now - PHONE_SEND_WINDOW)
        .order_by("created_at")
        .values_list("created_at", flat=True)[:PHONE_SEND_LIMIT]
    )
    if len(recent) >= PHONE_SEND_LIMIT:
        wait = int((recent[0] + PHONE_SEND_WINDOW - now).total_seconds()) + 1
        raise _rate_limited(max(1, wait))


def _lock_phone(phone: str) -> None:
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT pg_advisory_xact_lock(%s, hashtext(%s))", [_OTP_LOCK_NAMESPACE, phone]
        )


def _send_code(phone: str, ip: str, locale: str, purpose: str, scope: str = "") -> CodeSent:
    with transaction.atomic():
        _lock_phone(phone)
        _check_send_limits(phone, ip)
        otp_id = uuid4()
        code = otp_codes.derive_code(otp_id)
        OtpCode.objects.create(
            id=otp_id,
            phone=phone,
            code_hash=otp_codes.hash_code(phone, code),
            purpose=purpose,
            action_scope=scope,
            expires_at=timezone.now() + otp_codes.CODE_TTL,
        )
        action = scope.split(":", 1)[0] if scope else None
        queue_otp_sms(phone=phone, locale=locale, otp_id=otp_id, action=action)
    return CodeSent(mask_phone(phone), int(otp_codes.CODE_TTL.total_seconds()))


def _evaluate(otp: OtpCode | None, phone: str, code: str) -> ApiError | None:
    """Compte l'essai et renvoie l'erreur à lever, ou None si le code est accepté."""
    if otp is None or otp.consumed_at is not None:
        return ApiError("OTP_INVALID", _("Ce code n’est plus valable. Demandez-en un nouveau."))
    if otp.attempts >= otp_codes.MAX_ATTEMPTS:
        return _too_many_attempts()
    if otp.expires_at <= timezone.now():
        return ApiError("OTP_EXPIRED", _("Ce code a expiré. Demandez-en un nouveau."))
    otp.attempts += 1
    if not otp_codes.code_matches(phone, code, otp.code_hash):
        otp.save(update_fields=["attempts"])
        remaining = otp_codes.MAX_ATTEMPTS - otp.attempts
        if remaining == 0:
            return _too_many_attempts()
        message = ngettext(
            "Code incorrect. Il vous reste %(count)d essai.",
            "Code incorrect. Il vous reste %(count)d essais.",
            remaining,
        ) % {"count": remaining}
        return ApiError("OTP_INVALID", message)
    otp.consumed_at = timezone.now()
    otp.save(update_fields=["attempts", "consumed_at"])
    return None


def _too_many_attempts() -> ApiError:
    return ApiError(
        "OTP_TOO_MANY_ATTEMPTS",
        _("Trop d’essais pour ce code. Demandez un nouveau code."),
    )


def _consume_code(phone: str, purpose: str, scope: str, code: str) -> None:
    """Seul le dernier code envoyé compte ; l'essai est enregistré même en cas d'échec."""
    with transaction.atomic():
        otp = (
            OtpCode.objects.select_for_update()
            .filter(phone=phone, purpose=purpose, action_scope=scope)
            .order_by("-created_at")
            .first()
        )
        error = _evaluate(otp, phone, code)
    if error is not None:
        logger.info("auth.otp.failed")
        raise error


# --- Connexion et sessions (RG-AUTH-05) --------------------------------------------------------


def request_login_code(raw_phone: str, ip: str, locale: str | None) -> CodeSent:
    """AUTH-01/02 — même réponse que le numéro ait un compte ou non."""
    phone = _phone_or_error(raw_phone)
    known_locale = User.objects.filter(phone=phone).values_list("locale", flat=True).first()
    sent = _send_code(phone, ip, known_locale or _locale(locale), OtpCode.Purpose.LOGIN)
    logger.info("auth.otp.sent")
    return sent


def _open_session(user: User, ip: str, user_agent: str) -> tuple[AuthSession, SessionTokens]:
    refresh = tokens.new_refresh_token()
    now = timezone.now()
    session = AuthSession.objects.create(
        user=user,
        refresh_token_hash=tokens.hash_refresh_token(refresh),
        user_agent=user_agent[:255],
        ip=_ip_or_none(ip),
        expires_at=now + tokens.REFRESH_TTL,
    )
    User.objects.filter(pk=user.pk).update(last_login=now)
    access = tokens.issue_access_token(user.id, session.id, user.platform_role)
    expires_in = int(tokens.ACCESS_TTL.total_seconds())
    return session, SessionTokens(user, access, refresh, expires_in)


def verify_login_code(
    raw_phone: str, code: str, ip: str, user_agent: str, locale: str | None
) -> Login:
    """Vérifie le code ; crée le compte d'un numéro inconnu (nom demandé ensuite, DEC-050)."""
    phone = _phone_or_error(raw_phone)
    _consume_code(phone, OtpCode.Purpose.LOGIN, "", code)
    with transaction.atomic():
        user = User.objects.filter(phone=phone).first()
        is_new = user is None
        if user is None:
            user = User(phone=phone, locale=_locale(locale))
            user.set_unusable_password()
            user.save()
        elif user.status == User.Status.DELETED:
            raise _not_authenticated()
        _, session_tokens = _open_session(user, ip, user_agent)
    logger.info("auth.login")
    return Login(session_tokens, is_new)


def rotate_session(refresh_token: str, ip: str, user_agent: str) -> SessionTokens:
    """Chaque utilisation remplace la session ; un jeton déjà remplacé révoque tout (CA-AUTH-03)."""
    if not refresh_token:
        raise _not_authenticated()
    now = timezone.now()
    error: ApiError | None = None
    result: SessionTokens | None = None
    with transaction.atomic():
        session = (
            AuthSession.objects.select_for_update()
            .select_related("user")
            .filter(refresh_token_hash=tokens.hash_refresh_token(refresh_token))
            .first()
        )
        if session is None:
            error = _not_authenticated()
        elif session.replaced_by_id is not None:
            AuthSession.objects.filter(user_id=session.user_id, revoked_at__isnull=True).update(
                revoked_at=now
            )
            logger.warning("auth.session.reuse_detected")
            error = ApiError(
                "SESSION_REVOKED",
                _(
                    "Par sécurité, vous avez été déconnecté de tous vos appareils. "
                    "Reconnectez-vous."
                ),
                401,
            )
        elif (
            session.revoked_at is not None
            or session.expires_at <= now
            or session.user.status == User.Status.DELETED
        ):
            error = _not_authenticated()
        else:
            new_session, result = _open_session(session.user, ip, user_agent)
            session.revoked_at = now
            session.replaced_by = new_session
            session.save(update_fields=["revoked_at", "replaced_by"])
    # La révocation générale est validée avant de signaler l'erreur.
    if error is not None or result is None:
        raise error or _not_authenticated()
    return result


def close_session(refresh_token: str) -> None:
    if refresh_token:
        AuthSession.objects.filter(
            refresh_token_hash=tokens.hash_refresh_token(refresh_token), revoked_at__isnull=True
        ).update(revoked_at=timezone.now())


def authenticate_access(token: str) -> User | None:
    """Jeton d'accès valide et session non fermée (déconnexion ou vol), sinon None."""
    try:
        claims = tokens.read_access_token(token)
    except tokens.InvalidToken:
        return None
    session = (
        AuthSession.objects.select_related("user")
        .filter(pk=claims.session_id, user_id=claims.user_id)
        .first()
    )
    if session is None or (session.revoked_at is not None and session.replaced_by_id is None):
        return None
    if session.user.status == User.Status.DELETED:
        return None
    return session.user


# --- Actions sensibles (RG-AUTH-08) ------------------------------------------------------------


def _scope(action: str, target_id: UUID) -> str:
    if action not in SENSITIVE_ACTIONS:
        raise ApiError("VALIDATION_ERROR", _("Action inconnue."), 422)
    return f"{action}:{target_id}"


def request_action_code(user: User, action: str, target_id: UUID, ip: str) -> CodeSent:
    ensure_can_write(user)
    scope = _scope(action, target_id)
    return _send_code(user.phone, ip, user.locale, OtpCode.Purpose.SENSITIVE_ACTION, scope)


def verify_action_code(user: User, action: str, target_id: UUID, code: str) -> tuple[str, int]:
    """Un code vérifié donne un jeton d'action de 5 minutes pour cette seule action (B7)."""
    ensure_can_write(user)
    scope = _scope(action, target_id)
    _consume_code(user.phone, OtpCode.Purpose.SENSITIVE_ACTION, scope, code)
    return tokens.issue_action_token(user.id, scope), int(tokens.ACTION_TTL.total_seconds())


def require_action_token(user: User, action: str, target_id: UUID, token: str) -> None:
    """À appeler par chaque route sensible (dépenses, allocations, rôles) avant d'agir."""
    try:
        tokens.consume_action_token(token, user.id, _scope(action, target_id))
    except tokens.InvalidToken:
        raise ApiError(
            "ACTION_TOKEN_INVALID",
            _("Confirmez de nouveau cette action avec le code reçu par SMS."),
            403,
        ) from None


# --- Profil (AUTH-03) --------------------------------------------------------------------------


def profile_of(user: User) -> Profile:
    membership = Membership.objects.select_related("quartier").filter(user=user).first()
    followed = list(Quartier.objects.filter(followers__user=user, is_active=True).order_by("name"))
    badges = [
        (badge.badge.code, badge.badge.name, badge.badge.icon, badge.awarded_at)
        for badge in user.badges.select_related("badge").order_by("awarded_at")
    ]
    return Profile(user, membership, badges, followed)


def update_profile(user: User, *, full_name: str | None, locale: str | None) -> User:
    ensure_can_write(user)
    fields: list[str] = []
    if full_name is not None:
        cleaned = " ".join(full_name.split())
        if len(cleaned) < 2:
            raise ApiError(
                "VALIDATION_ERROR",
                _("Indiquez votre nom complet."),
                422,
                [{"field": "fullName", "code": "too_short"}],
            )
        user.full_name = cleaned
        fields.append("full_name")
    if locale is not None:
        user.locale = _locale(locale)
        fields.append("locale")
    if fields:
        user.save(update_fields=fields)
    return user
