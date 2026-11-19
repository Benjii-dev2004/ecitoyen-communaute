from typing import Any

from django.http import HttpRequest, JsonResponse
from django.utils.translation import gettext as _


class ApiError(Exception):
    """Erreur métier attendue : code stable en anglais, message traduit, statut HTTP (B10).

    Les services la lèvent ; le gestionnaire de l'API la transforme en `{ error: {...} }`.
    Le message ne contient jamais de donnée saisie (téléphone, code, jeton).
    """

    def __init__(
        self,
        code: str,
        message: str,
        status: int = 400,
        details: list[dict[str, str]] | None = None,
        headers: dict[str, str] | None = None,
    ) -> None:
        super().__init__(code)
        self.code = code
        self.message = message
        self.status = status
        self.details = details or []
        self.headers = headers or {}


def error_response(
    code: str, message: str, status: int, details: list[dict[str, str]] | None = None
) -> JsonResponse:
    return JsonResponse(
        {"error": {"code": code, "message": message, "details": details or []}}, status=status
    )


def api_error_response(exc: ApiError) -> JsonResponse:
    response = error_response(exc.code, exc.message, exc.status, exc.details)
    for name, value in exc.headers.items():
        response[name] = value
    return response


def not_found(request: HttpRequest, exception: Exception | None = None) -> JsonResponse:
    return error_response("NOT_FOUND", _("Cette page est introuvable."), 404)


def server_error(request: HttpRequest) -> JsonResponse:
    return error_response("INTERNAL_ERROR", _("Une erreur est survenue. Réessayez plus tard."), 500)


def csrf_failure(request: HttpRequest, reason: str = "", **kwargs: Any) -> JsonResponse:
    return error_response("CSRF_FAILED", _("Rechargez la page avant de réessayer."), 403)
