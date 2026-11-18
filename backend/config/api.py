import logging
from collections.abc import Callable
from functools import wraps

from django.conf import settings
from django.core.exceptions import PermissionDenied
from django.http import HttpRequest, HttpResponse, JsonResponse
from django.utils.translation import gettext as _
from ninja import NinjaAPI
from ninja.errors import HttpError, ValidationError

from apps.core.api import router
from apps.core.errors import error_response


def docs_access(view: Callable[..., HttpResponse]) -> Callable[..., HttpResponse]:
    @wraps(view)
    def guarded(request: HttpRequest, *args: object, **kwargs: object) -> HttpResponse:
        if settings.DEBUG or (
            request.user.is_authenticated and request.user.is_active and request.user.is_staff
        ):
            return view(request, *args, **kwargs)
        return error_response("FORBIDDEN", _("Accès réservé à l’équipe autorisée."), 403)

    return guarded


api = NinjaAPI(
    title="eCitoyen Niger", version="1.0.0", urls_namespace="api-v1", docs_decorator=docs_access
)


@api.exception_handler(ValidationError)
def validation_error(request: HttpRequest, exc: ValidationError) -> JsonResponse:
    # Ne jamais recopier input/ctx/msg : ils peuvent contenir téléphone, code ou jeton.
    details = [
        {"field": ".".join(str(part) for part in item["loc"]), "code": str(item["type"])}
        for item in exc.errors
    ]
    return error_response("VALIDATION_ERROR", _("Vérifiez les informations saisies."), 422, details)


@api.exception_handler(HttpError)
def http_error(request: HttpRequest, exc: HttpError) -> JsonResponse:
    codes = {401: "UNAUTHENTICATED", 403: "FORBIDDEN", 404: "NOT_FOUND", 405: "METHOD_NOT_ALLOWED"}
    return error_response(
        codes.get(exc.status_code, "REQUEST_FAILED"),
        _("Cette demande ne peut pas être traitée."),
        exc.status_code,
    )


@api.exception_handler(PermissionDenied)
def permission_error(request: HttpRequest, exc: PermissionDenied) -> JsonResponse:
    return error_response("FORBIDDEN", _("Vous ne pouvez pas effectuer cette action."), 403)


@api.exception_handler(Exception)
def unexpected_error(request: HttpRequest, exc: Exception) -> JsonResponse:
    logging.getLogger(__name__).error("request.failed")
    return error_response("INTERNAL_ERROR", _("Une erreur est survenue. Réessayez plus tard."), 500)


api.add_router("", router)
