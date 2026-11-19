"""Authentification des routes de l'API : en-tête `Authorization: Bearer <jeton d'accès>` (B10)."""

from typing import cast

from django.http import HttpRequest
from ninja.security import HttpBearer

from apps.users.models import User
from apps.users.services import authenticate_access


class AccessTokenAuth(HttpBearer):
    def authenticate(self, request: HttpRequest, token: str) -> User | None:
        return authenticate_access(token)


bearer = AccessTokenAuth()


def current_user(request: HttpRequest) -> User:
    """Utilisateur authentifié par `bearer` (Ninja le place dans `request.auth`)."""
    return cast(User, request.auth)  # type: ignore[attr-defined]
