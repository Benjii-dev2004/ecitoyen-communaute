from typing import Any

from django.http import HttpRequest, JsonResponse
from django.utils.translation import gettext as _


def error_response(
    code: str, message: str, status: int, details: list[dict[str, str]] | None = None
) -> JsonResponse:
    return JsonResponse(
        {"error": {"code": code, "message": message, "details": details or []}}, status=status
    )


def not_found(request: HttpRequest, exception: Exception | None = None) -> JsonResponse:
    return error_response("NOT_FOUND", _("Cette page est introuvable."), 404)


def server_error(request: HttpRequest) -> JsonResponse:
    return error_response("INTERNAL_ERROR", _("Une erreur est survenue. Réessayez plus tard."), 500)


def csrf_failure(request: HttpRequest, reason: str = "", **kwargs: Any) -> JsonResponse:
    return error_response("CSRF_FAILED", _("Rechargez la page avant de réessayer."), 403)
