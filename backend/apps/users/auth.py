"""Authentification des routes de l'API : en-tête `Authorization: Bearer <jeton d'accès>` (B10)."""

from typing import cast

from django.http import HttpRequest
from django.utils.translation import gettext as _
from ninja.security import HttpBearer

from apps.core.errors import ApiError
from apps.users.models import User
from apps.users.services import authenticate_access


class AccessTokenAuth(HttpBearer):
    def authenticate(self, request: HttpRequest, token: str) -> User | None:
        return authenticate_access(token)


bearer = AccessTokenAuth()


def current_user(request: HttpRequest) -> User:
    """Utilisateur authentifié par `bearer` (Ninja le place dans `request.auth`)."""
    return cast(User, request.auth)  # type: ignore[attr-defined]


def optional_user(request: HttpRequest) -> User | None:
    """Route publique qui reconnaît une personne connectée (don avec ou sans compte, DON-02).
    Un jeton présent mais invalide est refusé : l'application le renouvelle puis rejoue."""
    header = request.headers.get("Authorization", "")
    if not header:
        return None
    scheme, _separator, token = header.partition(" ")
    user = authenticate_access(token.strip()) if scheme.lower() == "bearer" else None
    if user is None:
        raise ApiError("NOT_AUTHENTICATED", _("Connectez-vous pour continuer."), 401)
    return user
