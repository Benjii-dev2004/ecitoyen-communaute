"""Boîte d'essai des SMS simulés (développement seulement, DEC-044)."""

from datetime import datetime

from django.http import HttpRequest, JsonResponse
from django.utils.translation import gettext as _
from ninja import Router

from apps.core.errors import error_response
from apps.core.schemas import ApiSchema, ErrorResponse
from apps.notifications.sms import outbox_available, read_outbox
from apps.users.phones import mask_phone

router = Router(tags=["Développement"])


class SimulatedSms(ApiSchema):
    to_masked: str
    body: str
    sent_at: datetime


@router.get(
    "/dev/sms-outbox",
    response={200: list[SimulatedSms], 404: ErrorResponse},
    by_alias=True,
    auth=None,
    operation_id="getDevSmsOutbox",
)
def sms_outbox(request: HttpRequest) -> list[SimulatedSms] | JsonResponse:
    """Derniers SMS simulés (10 min). Introuvable hors développement ou avec un vrai fournisseur."""
    if not outbox_available():
        return error_response("NOT_FOUND", _("Cette page est introuvable."), 404)
    return [
        SimulatedSms(
            to_masked=mask_phone(entry["to"]),
            body=entry["body"],
            sent_at=datetime.fromisoformat(entry["sentAt"]),
        )
        for entry in read_outbox()
    ]
