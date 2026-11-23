"""B7 — jetons d'accès, de rafraîchissement et d'action.

- Jeton d'accès : JWT signé (HS256), 15 minutes, identifiant et rôle plateforme (RG-AUTH-05).
- Jeton de rafraîchissement : 256 bits aléatoires ; seule son empreinte SHA-256 est enregistrée.
- Jeton d'action : JWT de 5 minutes lié à une seule action, utilisable une seule fois (RG-AUTH-08).
"""

import hashlib
import secrets
from dataclasses import dataclass
from datetime import timedelta
from typing import Any
from uuid import UUID, uuid4

import jwt
from django.conf import settings
from django.core.cache import cache
from django.utils import timezone

ACCESS_TTL = timedelta(minutes=15)
REFRESH_TTL = timedelta(days=30)
ACTION_TTL = timedelta(minutes=5)
_ALGORITHM = "HS256"
_ISSUER = "ecitoyen"


class InvalidToken(Exception):
    """Jeton absent, falsifié, expiré ou d'un autre type ; la cause n'est jamais détaillée."""


@dataclass(frozen=True)
class AccessClaims:
    user_id: UUID
    session_id: UUID
    role: str


def _encode(claims: dict[str, Any], ttl: timedelta) -> str:
    now = timezone.now()
    payload = {**claims, "iss": _ISSUER, "iat": now, "exp": now + ttl}
    return jwt.encode(payload, settings.JWT_SECRET, algorithm=_ALGORITHM)


def _decode(token: str, kind: str) -> dict[str, Any]:
    try:
        payload: dict[str, Any] = jwt.decode(
            token,
            settings.JWT_SECRET,
            algorithms=[_ALGORITHM],
            issuer=_ISSUER,
            # L'expiration fait foi. Refuser un `iat` « dans le futur » rejetait des jetons tout
            # neufs dès que l'horloge reculait d'une seconde ou que deux serveurs étaient décalés.
            options={"require": ["exp", "iat", "sub", "typ"], "verify_iat": False},
        )
    except jwt.PyJWTError as exc:
        raise InvalidToken from exc
    if payload.get("typ") != kind:
        raise InvalidToken
    return payload


def issue_access_token(user_id: UUID, session_id: UUID, role: str) -> str:
    return _encode(
        {"sub": str(user_id), "sid": str(session_id), "role": role, "typ": "access"}, ACCESS_TTL
    )


def read_access_token(token: str) -> AccessClaims:
    payload = _decode(token, "access")
    try:
        return AccessClaims(UUID(payload["sub"]), UUID(payload["sid"]), str(payload["role"]))
    except (KeyError, ValueError) as exc:
        raise InvalidToken from exc


def new_refresh_token() -> str:
    return secrets.token_urlsafe(32)


def hash_refresh_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def issue_action_token(user_id: UUID, scope: str) -> str:
    claims = {"sub": str(user_id), "scope": scope, "jti": uuid4().hex, "typ": "action"}
    return _encode(claims, ACTION_TTL)


def consume_action_token(token: str, user_id: UUID, scope: str) -> None:
    """Accepte le jeton une seule fois, pour cet utilisateur et cette action précise."""
    payload = _decode(token, "action")
    if payload.get("sub") != str(user_id) or payload.get("scope") != scope:
        raise InvalidToken
    jti = payload.get("jti")
    if not isinstance(jti, str) or not cache.add(
        f"action-token:{jti}", 1, timeout=int(ACTION_TTL.total_seconds()) + 60
    ):
        raise InvalidToken
