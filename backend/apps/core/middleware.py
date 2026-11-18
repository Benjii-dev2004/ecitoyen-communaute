import logging
from collections.abc import Callable
from time import monotonic
from uuid import UUID, uuid4

from django.http import HttpRequest, HttpResponse
from django.utils.translation import gettext as _

from .errors import error_response

logger = logging.getLogger(__name__)


class RequestLogMiddleware:
    def __init__(self, get_response: Callable[[HttpRequest], HttpResponse]) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        started = monotonic()
        try:
            request_id = str(UUID(request.headers.get("X-Request-ID", "")))
        except ValueError:
            request_id = str(uuid4())
        response = self.get_response(request)
        if (
            request.path.startswith("/api/")
            and response.status_code >= 400
            and not response.get("Content-Type", "").startswith("application/json")
        ):
            original = response
            code = {404: "NOT_FOUND", 405: "METHOD_NOT_ALLOWED", 403: "FORBIDDEN"}.get(
                original.status_code, "REQUEST_FAILED"
            )
            response = error_response(
                code, _("Cette demande ne peut pas être traitée."), original.status_code
            )
            if original.has_header("Allow"):
                response["Allow"] = original["Allow"]
        response["X-Request-ID"] = request_id
        logger.info(
            "request.completed",
            extra={
                "request_id": request_id,
                "status": response.status_code,
                "duration_ms": int((monotonic() - started) * 1000),
            },
        )
        return response
