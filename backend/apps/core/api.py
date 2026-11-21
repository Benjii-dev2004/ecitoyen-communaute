from django.http import HttpRequest, JsonResponse
from django.utils.translation import gettext as _
from ninja import Router

from apps.notifications.sms import outbox_available
from apps.parameters.services import get_int
from apps.payments.services import donation_settings

from . import services
from .errors import error_response
from .schemas import DonationConfig, ErrorResponse, HealthResponse, PublicConfig

router = Router(tags=["Socle"])


@router.get("/health/live", response=HealthResponse, operation_id="getLiveness", auth=None)
def liveness(request: HttpRequest) -> HealthResponse:
    """B17 — disponibilité du processus, sans accès aux données personnelles."""
    return HealthResponse()


@router.get(
    "/health/ready",
    response={200: HealthResponse, 503: ErrorResponse},
    operation_id="getReadiness",
    auth=None,
)
def readiness(request: HttpRequest) -> HealthResponse | JsonResponse:
    """B17 — base, cache, stockage et worker ; aucun détail interne public."""
    if not services.is_ready():
        return error_response("SERVICE_UNAVAILABLE", _("Service temporairement indisponible."), 503)
    return HealthResponse()


@router.get(
    "/config/public",
    response=PublicConfig,
    by_alias=True,
    operation_id="getPublicConfig",
    auth=None,
)
def public_config(request: HttpRequest) -> PublicConfig:
    """B10/B15 — configuration publique sans secret ni numéro de téléphone.

    `simulatedSms` signale un serveur de développement aux SMS simulés (DEC-044).
    """
    return PublicConfig(
        simulated_sms=outbox_available(),
        donations=DonationConfig.model_validate(donation_settings()),
        vote_threshold=get_int("vote.threshold_amount", 100_000),
    )
