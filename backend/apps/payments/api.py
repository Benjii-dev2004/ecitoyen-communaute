"""Routes des dons et des paiements (B10). La logique est dans `services` ; ici, validation et
droits."""

from uuid import UUID

from django.core.cache import cache
from django.http import HttpRequest
from django.utils import timezone
from django.utils.translation import gettext as _
from ninja import Header, Query, Router, Status
from pydantic import Field

from apps.core.errors import ApiError
from apps.core.ratelimit import client_ip
from apps.core.schemas import ApiSchema, ErrorResponse
from apps.payments import services
from apps.payments.models import Donation
from apps.payments.schemas import (
    DonationIn,
    DonationOut,
    DonationStatusOut,
    EstimateOut,
    MyDonationOut,
    PaymentMethod,
    ReceiptOut,
    WebhookOut,
)
from apps.users.auth import bearer, current_user, optional_user

router = Router(tags=["Dons"])
# L'application interroge le statut toutes les 3 s ; l'agrégateur, au plus toutes les 15 s.
POLL_CHECK_SECONDS = 15


class EstimateQuery(ApiSchema):
    amount: int = Field(gt=0, le=100_000_000)
    method: PaymentMethod
    cover_fees: bool = False
    platform_tip: int = Field(0, ge=0, le=services.MAX_PLATFORM_TIP)


def _key(raw: str | None) -> UUID:
    try:
        return UUID(str(raw))
    except ValueError:
        raise ApiError(
            "VALIDATION_ERROR",
            _("Clé d’unicité manquante ou invalide."),
            422,
            [{"field": "Idempotency-Key", "code": "invalid"}],
        ) from None


@router.post(
    "/donations",
    response={200: DonationOut, 201: DonationOut, 401: ErrorResponse, 404: ErrorResponse,
              409: ErrorResponse, 422: ErrorResponse, 429: ErrorResponse, 502: ErrorResponse},
    by_alias=True,
    auth=None,
    operation_id="createDonation",
)  # fmt: skip
def create_donation(
    request: HttpRequest,
    payload: DonationIn,
    idempotency_key: str = Header(..., alias="Idempotency-Key"),  # type: ignore[type-arg]
) -> Status[DonationOut]:
    """DON-02, B6.2 — don avec ou sans compte. Même clé d'unicité : même don (RG-DON-07)."""
    donation, created = services.create_donation(
        services.DonationRequest(
            idempotency_key=_key(idempotency_key),
            quartier_id=payload.quartier_id,
            project_id=payload.project_id,
            amount=payload.amount,
            method=payload.method,
            phone=payload.phone,
            donor_name=payload.donor_name,
            is_anonymous=payload.is_anonymous,
            cover_fees=payload.cover_fees,
            platform_tip=payload.platform_tip,
        ),
        optional_user(request),
        client_ip(request.META),
    )
    donation = Donation.objects.select_related("quartier", "project").get(pk=donation.pk)
    return Status(201 if created else 200, DonationOut.of(donation))


@router.get(
    "/donations/{donation_id}",
    response={200: DonationStatusOut, 404: ErrorResponse},
    by_alias=True,
    auth=None,
    operation_id="getDonationStatus",
)
def donation_status(request: HttpRequest, donation_id: UUID) -> DonationStatusOut:
    """B6.2 étape 3 — statut et montant seulement. Un don en attente depuis un moment est
    vérifié auprès de l'agrégateur (au plus toutes les 15 s), en secours de sa notification."""
    donation = Donation.objects.filter(pk=donation_id).first()
    if donation is None:
        raise ApiError("NOT_FOUND", _("Ce don est introuvable."), 404)
    age = (timezone.now() - donation.created_at).total_seconds()
    if (
        donation.status == Donation.Status.PENDING
        and age >= POLL_CHECK_SECONDS
        and cache.add(f"donation-poll:{donation.pk}", 1, POLL_CHECK_SECONDS)
    ):
        donation = services.refresh_donation(donation)
    return DonationStatusOut(id=donation.id, status=donation.status, amount=donation.amount)  # type: ignore[arg-type]


@router.get(
    "/donations/{ref}/receipt",
    response={200: ReceiptOut, 404: ErrorResponse},
    by_alias=True,
    auth=None,
    operation_id="getDonationReceipt",
)
def receipt(request: HttpRequest, ref: str) -> ReceiptOut:
    """DON-07 — reçu public : sans numéro de téléphone, avec les lignes du registre."""
    donation = services.find_for_receipt(ref)
    return ReceiptOut.of(donation, services.ledger_entries(donation))


@router.get(
    "/payments/fees-estimate",
    response={200: EstimateOut, 422: ErrorResponse},
    by_alias=True,
    auth=None,
    operation_id="estimateFees",
)
def fees_estimate(request: HttpRequest, query: Query[EstimateQuery]) -> EstimateOut:
    """B6.1 — frais estimés avant paiement ; les frais réels viennent de l'agrégateur."""
    return EstimateOut.of(
        services.estimate(query.amount, query.method, query.cover_fees, query.platform_tip)
    )


@router.post(
    "/payments/webhooks/{provider}",
    response={200: WebhookOut, 400: ErrorResponse, 401: ErrorResponse, 404: ErrorResponse},
    by_alias=True,
    auth=None,
    operation_id="receivePaymentWebhook",
)
def webhook(request: HttpRequest, provider: str) -> WebhookOut:
    """B6.2 étape 4 — notification de l'agrégateur, enregistrée une seule fois. Le don n'est
    crédité qu'après vérification du statut auprès de l'agrégateur (RG-DON-02)."""
    result = services.receive_notification(provider, dict(request.headers), request.body)
    if result == "bad_signature":
        raise ApiError("SIGNATURE_INVALID", _("Signature invalide."), 401)
    return WebhookOut(result=result)  # type: ignore[arg-type]


@router.get(
    "/me/donations",
    response={200: list[MyDonationOut], 401: ErrorResponse},
    by_alias=True,
    auth=bearer,
    operation_id="listMyDonations",
    tags=["Moi"],
)
def my_donations(request: HttpRequest) -> list[MyDonationOut]:
    """DON-08 — historique de mes dons (100 derniers)."""
    return [MyDonationOut.of(donation) for donation in services.my_donations(current_user(request))]
