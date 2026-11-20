"""A8.3 et B6 — dons : création, confirmation vérifiée, expiration, reçu, remboursement,
réconciliation.

Règles absolues (B23) :
- un don n'est crédité qu'après vérification du statut auprès de l'agrégateur (RG-DON-02),
  jamais sur la seule foi d'une notification ;
- une clé d'unicité par tentative : un double clic ne crée jamais deux dons (RG-DON-07) ;
- l'écriture du registre et le changement de statut du don sont dans la même transaction ;
- seul le service du registre écrit dans le registre.
"""

import json
import logging
import math
import unicodedata
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo

from django.conf import settings
from django.db import IntegrityError, transaction
from django.db.models import Q, Sum
from django.utils import timezone
from django.utils.translation import gettext as _

from apps.audit import services as audit
from apps.core.errors import ApiError
from apps.core.models import MobileMoneyMethod
from apps.core.ratelimit import hit
from apps.geo import services as geo
from apps.geo.models import Quartier
from apps.ledger import services as ledger
from apps.ledger.models import LedgerAccount, LedgerLine, LedgerTransaction
from apps.notifications import services as notifications
from apps.parameters.services import get_int, get_setting
from apps.payments.models import Donation, ReconciliationReport, WebhookEvent
from apps.payments.providers import PaymentProviderError, get_payment_provider
from apps.projects.models import Project
from apps.users.models import User
from apps.users.phones import InvalidPhone, normalize_phone

logger = logging.getLogger(__name__)
NIAMEY = ZoneInfo("Africa/Niamey")

ONLINE_METHODS = (
    MobileMoneyMethod.AIRTEL_MONEY,
    MobileMoneyMethod.MOOV_MONEY,
    MobileMoneyMethod.ZAMANI_CASH,
    MobileMoneyMethod.CARD,
)
MOBILE_METHODS = ONLINE_METHODS[:3]
OPEN_PROJECT_STATES = (Project.Status.FUNDRAISING, Project.Status.IN_PROGRESS)
CHECK_PENDING_AFTER = timedelta(minutes=10)
EXPIRE_AFTER = timedelta(minutes=30)
# B13 : 10 dons par heure et par numéro.
DONATIONS_PER_PHONE_PER_HOUR = 10
MAX_PLATFORM_TIP = 100_000
DEFAULT_RATE_PERCENT = 1.5


@dataclass(frozen=True)
class Estimate:
    amount: int
    fee: int
    platform_tip: int
    total: int
    credited: int


@dataclass(frozen=True)
class DonationRequest:
    idempotency_key: UUID
    quartier_id: UUID | None
    project_id: UUID | None
    amount: int
    method: str
    phone: str
    donor_name: str
    is_anonymous: bool
    cover_fees: bool
    platform_tip: int


# --- Montants et frais (RG-DON-01, RG-DON-06, B6.1) --------------------------------------------


def _rate(method: str) -> float:
    rates = get_setting("fees.estimated_rates", {})
    value = (
        rates.get(method, DEFAULT_RATE_PERCENT) if isinstance(rates, dict) else DEFAULT_RATE_PERCENT
    )
    return float(value) / 100


def estimate(amount: int, method: str, cover_fees: bool, platform_tip: int = 0) -> Estimate:
    """Frais estimés avant paiement. Frais couverts : le total est majoré pour que le coffre
    reçoive au moins le montant choisi ; sinon les frais sont déduits du don (RG-DON-06)."""
    rate = _rate(method)
    base = amount + platform_tip
    if cover_fees:
        total = math.ceil(base / (1 - rate)) if rate < 1 else base
        fee = total - base
        return Estimate(amount, fee, platform_tip, total, amount)
    fee = math.ceil(base * rate)
    return Estimate(amount, fee, platform_tip, base, amount - fee)


def _amounts(name: str, fallback: list[int]) -> list[int]:
    value = get_setting(name, fallback)
    if not isinstance(value, list) or not all(isinstance(item, int) for item in value):
        return fallback
    return value


@dataclass(frozen=True)
class DonationSettings:
    min_amount: int
    max_amount: int
    suggested_amounts: list[int]
    tip_suggestions: list[int]
    simulated: bool


def donation_settings() -> DonationSettings:
    """Paramètres publics des dons (DON-04, RG-DON-01, RG-DON-09), sans aucun secret."""
    return DonationSettings(
        min_amount=get_int("donation.min_amount", 100),
        max_amount=get_int("donation.max_amount", 1_000_000),
        suggested_amounts=_amounts("donation.suggested_amounts", [500, 1000, 2000, 5000]),
        tip_suggestions=_amounts("donation.tip_suggestions", [100, 200, 500]),
        simulated=settings.PAYMENT_PROVIDER == "mock",
    )


def _check_amounts(amount: int, platform_tip: int) -> None:
    minimum = get_int("donation.min_amount", 100)
    maximum = get_int("donation.max_amount", 1_000_000)
    if not minimum <= amount <= maximum:
        raise ApiError(
            "AMOUNT_OUT_OF_RANGE",
            _("Un don va de %(min)s à %(max)s FCFA.")
            % {"min": _fcfa(minimum), "max": _fcfa(maximum)},
            422,
            [{"field": "amount", "code": "out_of_range"}],
        )
    if not 0 <= platform_tip <= MAX_PLATFORM_TIP:
        raise ApiError(
            "VALIDATION_ERROR",
            _("Contribution à la plateforme invalide."),
            422,
            [{"field": "platformTip", "code": "out_of_range"}],
        )


def _fcfa(amount: int) -> str:
    return f"{amount:,}".replace(",", " ")


def _plain(text: str, limit: int) -> str:
    """Sans accents pour les SMS (A9 : moins cher), tronqué proprement."""
    ascii_text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return ascii_text[:limit].strip()


def masked_name(name: str) -> str:
    """RG-DON-05 — « Aïcha Moussa » devient « A*** M*** »."""
    return " ".join(f"{part[0].upper()}***" for part in name.split()[:2] if part)


# --- Création (B6.2, étapes 1 et 2) ------------------------------------------------------------


def _destination(request: DonationRequest) -> tuple[Quartier, Project | None]:
    if request.project_id is not None:
        project = (
            Project.objects.select_related("quartier")
            .filter(pk=request.project_id, quartier__is_active=True)
            .first()
        )
        if project is None:
            raise ApiError("NOT_FOUND", _("Ce projet est introuvable."), 404)
        if project.status not in OPEN_PROJECT_STATES:
            raise ApiError(
                "PROJECT_NOT_FUNDRAISING",
                _("Ce projet ne reçoit plus de dons. Vous pouvez donner au coffre du quartier."),
                409,
            )
        quartier = project.quartier
    elif request.quartier_id is not None:
        quartier, project = geo.get_visible(request.quartier_id), None
    else:
        raise ApiError(
            "VALIDATION_ERROR",
            _("Choisissez le quartier ou le projet à soutenir."),
            422,
            [{"field": "quartierId", "code": "required"}],
        )
    geo.ensure_accepts_donations(quartier)  # RG-DON-04, CA-QRT-03
    return quartier, project


def _payer_phone(request: DonationRequest, user: User | None) -> str:
    raw = request.phone.strip() or (user.phone if user else "")
    if not raw:
        if request.method in MOBILE_METHODS:
            raise ApiError(
                "VALIDATION_ERROR",
                _("Indiquez le numéro qui va payer."),
                422,
                [{"field": "phone", "code": "required"}],
            )
        return ""
    try:
        return normalize_phone(raw)
    except InvalidPhone:
        raise ApiError(
            "VALIDATION_ERROR",
            _("Ce numéro n’est pas valide."),
            422,
            [{"field": "phone", "code": "phone_invalid"}],
        ) from None


def notify_url(provider_code: str) -> str:
    return f"{settings.API_URL}/api/v1/payments/webhooks/{provider_code}"


def create_donation(request: DonationRequest, user: User | None, ip: str) -> tuple[Donation, bool]:
    """Renvoie (don, créé). Une clé déjà vue renvoie le don existant, sans en créer (CA-DON-03)."""
    existing = Donation.objects.filter(idempotency_key=request.idempotency_key).first()
    if existing is not None:
        return existing, False
    if user is not None:
        from apps.users.services import ensure_can_write

        ensure_can_write(user)
    if request.method not in ONLINE_METHODS:
        raise ApiError(
            "VALIDATION_ERROR",
            _("Moyen de paiement non disponible."),
            422,
            [{"field": "method", "code": "invalid"}],
        )
    _check_amounts(request.amount, request.platform_tip)
    quartier, project = _destination(request)
    phone = _payer_phone(request, user)
    limited = hit("donation-phone", phone or ip, DONATIONS_PER_PHONE_PER_HOUR, 3600)
    if not limited.allowed:
        raise ApiError(
            "RATE_LIMITED",
            _("Trop de dons en peu de temps. Réessayez dans une heure."),
            429,
            headers={"Retry-After": str(limited.retry_after)},
        )
    provider = get_payment_provider()
    figures = estimate(request.amount, request.method, request.cover_fees, request.platform_tip)
    name = (user.full_name if user else request.donor_name).strip()[:120]
    try:
        with transaction.atomic():
            donation = Donation.objects.create(
                idempotency_key=request.idempotency_key,
                donor=user,
                donor_name=name,
                donor_phone=phone,
                is_anonymous=request.is_anonymous or not name,
                quartier=quartier,
                project=project,
                amount=request.amount,
                fee_amount=figures.fee,
                cover_fees=request.cover_fees,
                platform_tip=request.platform_tip,
                total_charged=figures.total,
                method=request.method,
                provider=provider.code,
            )
    except IntegrityError:
        # Deux envois simultanés de la même clé : le premier a gagné.
        return Donation.objects.get(idempotency_key=request.idempotency_key), False
    try:
        init = provider.initiate(
            reference=str(donation.pk),
            amount=donation.total_charged,
            method=donation.method,
            phone=phone,
            description=f"Don eCitoyen {donation.short_ref}",
            notify_url=notify_url(provider.code),
        )
    except PaymentProviderError:
        Donation.objects.filter(pk=donation.pk).update(status=Donation.Status.FAILED)
        raise ApiError(
            "PAYMENT_UNAVAILABLE",
            _("Le paiement est momentanément indisponible. Réessayez dans quelques minutes."),
            502,
        ) from None
    donation.provider_ref = init.provider_ref
    donation.save(update_fields=["provider_ref"])
    return donation, True


# --- Notifications et vérification (B6.2, étapes 4 et 5) ---------------------------------------


def receive_notification(provider_code: str, headers: dict[str, str], body: bytes) -> str:
    """Enregistre la notification une seule fois, vérifie sa signature, puis consulte le statut
    auprès de l'agrégateur. Renvoie « processed », « duplicate », « bad_signature »…"""
    try:
        provider = get_payment_provider(provider_code)
    except PaymentProviderError:
        raise ApiError("NOT_FOUND", _("Cette page est introuvable."), 404) from None
    try:
        parsed = provider.parse_notification(headers, body)
    except PaymentProviderError:
        raise ApiError("VALIDATION_ERROR", _("Notification illisible."), 400) from None
    try:
        payload: Any = json.loads(body)
    except ValueError:
        payload = {"raw": body.decode(errors="replace")[:4000]}
    try:
        with transaction.atomic():
            event, created = WebhookEvent.objects.get_or_create(
                provider=provider.code,
                external_id=parsed.event_id,
                defaults={"payload": payload, "signature_ok": parsed.signature_ok},
            )
    except IntegrityError:
        return "duplicate"
    if not created:
        return "duplicate"
    if not parsed.signature_ok:
        event.error = "SIGNATURE"
        event.save(update_fields=["error"])
        logger.warning("payment.webhook.rejected")
        return "bad_signature"
    donation = Donation.objects.filter(
        provider=provider.code, provider_ref=parsed.provider_ref
    ).first()
    if donation is None:
        event.error = "UNKNOWN_REFERENCE"
        event.save(update_fields=["error"])
        return "unknown"
    refresh_donation(donation)
    event.processed_at = timezone.now()
    event.save(update_fields=["processed_at"])
    return "processed"


def refresh_donation(donation: Donation) -> Donation:
    """Consulte l'agrégateur et applique sa réponse ; sans effet si le don n'est plus en attente."""
    if donation.status != Donation.Status.PENDING or not donation.provider_ref:
        return donation
    try:
        status = get_payment_provider(donation.provider).check(donation.provider_ref)
    except PaymentProviderError:
        return donation
    if status.state == "SUCCEEDED":
        return settle_success(donation.pk, status.fee)
    if status.state == "FAILED":
        return close_unpaid(donation.pk, Donation.Status.FAILED)
    return donation


def _target_account(donation: Donation) -> LedgerAccount:
    if donation.project_id is not None:
        assert donation.project is not None
        return ledger.open_account(
            LedgerAccount.Type.PROJECT,
            f"Projet — {donation.project.title}",
            project_id=donation.project_id,
        )
    return ledger.open_account(
        LedgerAccount.Type.QUARTIER_COFFRE,
        f"Coffre — {donation.quartier.name}",
        quartier_id=donation.quartier_id,
    )


def _record_ledger(donation: Donation, fee: int) -> None:
    """B5 — écritures types d'un don, frais et contribution à la plateforme."""
    donors = ledger.system_account(LedgerAccount.Type.EXTERNAL_DONORS)
    fees = ledger.system_account(LedgerAccount.Type.PAYMENT_FEES)
    platform = ledger.system_account(LedgerAccount.Type.PLATFORM)
    target = _target_account(donation)
    label = f"Don {donation.short_ref}"
    tip = donation.platform_tip
    record = ledger.record_transaction
    Movement = ledger.Movement
    if donation.cover_fees:
        # Le donateur a payé les frais : le coffre reçoit le montant, les frais vont aux frais.
        base = donation.total_charged - tip
        lines = [Movement(donors, -base), Movement(target, base - fee)]
        if fee:
            lines.append(Movement(fees, fee))
        record(type="DONATION", description=label, movements=lines, donation_id=donation.pk)
        tip_fee = 0
    else:
        # Frais déduits : chaque part (don, contribution) supporte sa part des frais réels.
        tip_fee = (fee * tip) // donation.total_charged if tip else 0
        if tip - tip_fee <= 0:
            tip_fee = 0
        share = fee - tip_fee
        record(
            type="DONATION",
            description=label,
            movements=[Movement(donors, -donation.amount), Movement(target, donation.amount)],
            donation_id=donation.pk,
        )
        if share:
            record(
                type="PAYMENT_FEE",
                description=f"Frais du don {donation.short_ref}",
                movements=[Movement(target, -share), Movement(fees, share)],
                donation_id=donation.pk,
            )
    if tip:
        lines = [Movement(donors, -tip), Movement(platform, tip - tip_fee)]
        if tip_fee:
            lines.append(Movement(fees, tip_fee))
        record(
            type="PLATFORM_CONTRIBUTION",
            description=f"Contribution du don {donation.short_ref}",
            movements=lines,
            donation_id=donation.pk,
        )


def settle_success(donation_id: UUID, real_fee: int | None) -> Donation:
    """B6.2 étape 5 — une seule transaction : don réussi, frais réels, registre, audit."""
    with transaction.atomic():
        donation = (
            Donation.objects.select_for_update(of=("self",))
            .select_related("quartier", "project")
            .get(pk=donation_id)
        )
        if donation.status != Donation.Status.PENDING:
            return donation  # CA-DON-02 : une seconde confirmation ne crédite rien.
        fee = real_fee if real_fee is not None else donation.fee_amount
        _record_ledger(donation, fee)
        donation.status = Donation.Status.SUCCEEDED
        donation.fee_amount = fee
        donation.confirmed_at = timezone.now()
        donation.save(update_fields=["status", "fee_amount", "confirmed_at"])
        audit.record(
            "donation.succeeded",
            "payments.Donation",
            str(donation.pk),
            actor_id=donation.donor_id,
            after={"amount": donation.amount, "fee": fee, "tip": donation.platform_tip},
        )
        transaction.on_commit(lambda: _after_success(donation.pk))
    logger.info("payment.donation.succeeded")
    return donation


def _receipt_url(donation: Donation) -> str:
    return f"{settings.APP_URL}/recu/{donation.short_ref}"


def _after_success(donation_id: UUID) -> None:
    """B12 « don réussi » : reçu par SMS (DON-07, CA-DON-04) et notification dans l'application.
    Les points arrivent avec l'étape 10 ; la progression d'un projet est lue dans le registre."""
    donation = Donation.objects.select_related("quartier", "donor").get(pk=donation_id)
    place = _plain(donation.quartier.name, 28)
    if donation.donor_phone:
        body = (
            f"eCitoyen : merci ! Don de {_fcfa(donation.amount)} FCFA pour {place} recu. "
            f"Ref {donation.short_ref}. Registre : {_receipt_url(donation)}"
        )
        locale = donation.donor.locale if donation.donor else "fr"
        notifications.queue_sms(
            phone=donation.donor_phone, locale=locale, template="donation_receipt", body=body
        )
    if donation.donor_id:
        notifications.notify(
            donation.donor_id,
            type="DONATION_SUCCEEDED",
            title="Don confirmé",
            body=(
                f"Merci ! Votre don de {_fcfa(donation.amount)} FCFA pour {donation.quartier.name} "
                f"est inscrit au registre public. Réf. {donation.short_ref}."
            ),
            data={"screen": "receipt", "ref": donation.short_ref},
        )


def close_unpaid(donation_id: UUID, status: str) -> Donation:
    """Échec ou expiration (RG-DON-08) ; le donateur connecté est invité à réessayer (A9)."""
    with transaction.atomic():
        donation = (
            Donation.objects.select_for_update(of=("self",))
            .select_related("quartier")
            .get(pk=donation_id)
        )
        if donation.status != Donation.Status.PENDING:
            return donation
        donation.status = status
        donation.save(update_fields=["status"])
        if donation.donor_id:
            notifications.notify(
                donation.donor_id,
                type="DONATION_FAILED",
                title="Don non abouti",
                body=(
                    f"Votre don de {_fcfa(donation.amount)} FCFA pour {donation.quartier.name} "
                    "n'a pas abouti. Aucun montant n'a été inscrit. Vous pouvez réessayer."
                ),
                data={"screen": "donate", "quartier": donation.quartier.slug},
            )
    return donation


def check_pending(now: datetime | None = None) -> dict[str, int]:
    """B11 — dons en attente depuis 10 min : interroger l'agrégateur ; 30 min : « expiré »."""
    now = now or timezone.now()
    checked = expired = 0
    for donation in Donation.objects.filter(
        status=Donation.Status.PENDING, created_at__lt=now - CHECK_PENDING_AFTER
    ).order_by("created_at")[:500]:
        refresh_donation(donation)
        checked += 1
    for donation_id in Donation.objects.filter(
        status=Donation.Status.PENDING, created_at__lt=now - EXPIRE_AFTER
    ).values_list("id", flat=True)[:500]:
        close_unpaid(donation_id, Donation.Status.EXPIRED)
        expired += 1
    return {"checked": checked, "expired": expired}


# --- Remboursement (DON-10, RG-DON-10) ---------------------------------------------------------


def refund(donation_id: UUID, actor_id: UUID, reason: str) -> Donation:
    """Réservé aux admins : écriture inverse publique, motif obligatoire, SMS au donateur.
    Les frais déjà prélevés par l'agrégateur ne reviennent pas : seul le crédité est rendu."""
    reason = reason.strip()
    if not reason:
        raise ApiError("VALIDATION_ERROR", _("Indiquez le motif du remboursement."), 422)
    with transaction.atomic():
        donation = (
            Donation.objects.select_for_update(of=("self",))
            .select_related("quartier", "project")
            .get(pk=donation_id)
        )
        if donation.status != Donation.Status.SUCCEEDED:
            raise ApiError(
                "DONATION_NOT_REFUNDABLE", _("Seul un don réussi peut être remboursé."), 409
            )
        target = _target_account(donation)
        platform = ledger.system_account(LedgerAccount.Type.PLATFORM)
        credited = LedgerLine.objects.filter(transaction__donation=donation)
        to_target = int(
            credited.filter(account=target).aggregate(total=Sum("amount"))["total"] or 0
        )
        to_platform = int(
            credited.filter(account=platform).aggregate(total=Sum("amount"))["total"] or 0
        )
        donors = ledger.system_account(LedgerAccount.Type.EXTERNAL_DONORS)
        lines = [ledger.Movement(donors, to_target + to_platform)]
        if to_target:
            lines.append(ledger.Movement(target, -to_target))
        if to_platform:
            lines.append(ledger.Movement(platform, -to_platform))
        try:
            ledger.record_transaction(
                type="REFUND",
                description=f"Remboursement du don {donation.short_ref}",
                movements=lines,
                reason=reason,
                donation_id=donation.pk,
                created_by_id=actor_id,
            )
        except ledger.InsufficientFunds:
            raise ApiError(
                "INSUFFICIENT_FUNDS",
                _("Le coffre n’a plus assez de fonds pour ce remboursement."),
                409,
            ) from None
        donation.status = Donation.Status.REFUNDED
        donation.save(update_fields=["status"])
        audit.record(
            "donation.refunded",
            "payments.Donation",
            str(donation.pk),
            actor_id=actor_id,
            before={"status": Donation.Status.SUCCEEDED},
            after={
                "status": Donation.Status.REFUNDED,
                "reason": reason,
                "amount": to_target + to_platform,
            },
        )
        if donation.donor_phone:
            notifications.queue_sms(
                phone=donation.donor_phone,
                locale=donation.donor.locale if donation.donor else "fr",
                template="donation_refund",
                body=(
                    f"eCitoyen : votre don Ref {donation.short_ref} a ete rembourse "
                    f"({_fcfa(to_target + to_platform)} FCFA). Motif : {_plain(reason, 60)}"
                ),
            )
    return donation


# --- Reçu et affichage public (DON-07, RG-DON-05) ----------------------------------------------


def find_for_receipt(ref: str) -> Donation:
    queryset = Donation.objects.select_related("quartier", "project")
    try:
        donation = queryset.filter(pk=UUID(ref)).first()
    except ValueError:
        donation = queryset.filter(short_ref=ref.upper()[:8]).first()
    if donation is None:
        raise ApiError("NOT_FOUND", _("Ce reçu est introuvable."), 404)
    return donation


def public_donor(donation: Donation) -> str | None:
    """Nom masqué, ou None pour un don anonyme. Jamais le numéro (RG-DON-05)."""
    if donation.is_anonymous or not donation.donor_name.strip():
        return None
    return masked_name(donation.donor_name)


def ledger_entries(donation: Donation) -> list[LedgerTransaction]:
    return list(LedgerTransaction.objects.filter(donation=donation).order_by("seq"))


def my_donations(user: User) -> list[Donation]:
    return list(
        Donation.objects.filter(donor=user)
        .select_related("quartier", "project")
        .order_by("-created_at")[:100]
    )


# --- Réconciliation (B5, B11) ------------------------------------------------------------------


def _day_bounds(day: date) -> tuple[datetime, datetime]:
    start = datetime.combine(day, time.min, tzinfo=NIAMEY)
    return start, start + timedelta(days=1)


def reconcile(day: date, provider_code: str | None = None) -> ReconciliationReport:
    """Encaissements confirmés dans le registre comparés au relevé de l'agrégateur, opérateur par
    opérateur. Idempotente : un rapport par jour et par agrégateur."""
    provider = get_payment_provider(provider_code)
    existing = ReconciliationReport.objects.filter(date=day, provider=provider.code).first()
    if existing is not None:
        return existing
    start, end = _day_bounds(day)
    donors = ledger.system_account(LedgerAccount.Type.EXTERNAL_DONORS)
    rows = (
        LedgerLine.objects.filter(
            account=donors,
            amount__lt=0,
            transaction__donation__provider=provider.code,
            transaction__donation__confirmed_at__gte=start,
            transaction__donation__confirmed_at__lt=end,
        )
        .filter(Q(transaction__type="DONATION") | Q(transaction__type="PLATFORM_CONTRIBUTION"))
        .values_list(
            "transaction__donation__method", "transaction__donation__provider_ref", "amount"
        )
    )
    ledger_by_method: dict[str, int] = {}
    ledger_refs: dict[str, int] = {}
    for method, provider_ref, amount in rows:
        ledger_by_method[method] = ledger_by_method.get(method, 0) - amount
        if provider_ref:
            ledger_refs[provider_ref] = ledger_refs.get(provider_ref, 0) - amount
    provider_by_method: dict[str, int] = {}
    provider_refs: dict[str, int] = {}
    for line in provider.statement(day):
        provider_by_method[line.method] = provider_by_method.get(line.method, 0) + line.amount
        provider_refs[line.provider_ref] = line.amount
    methods = sorted(set(ledger_by_method) | set(provider_by_method))
    details: dict[str, Any] = {
        "byMethod": {
            method: {
                "ledger": ledger_by_method.get(method, 0),
                "provider": provider_by_method.get(method, 0),
                "difference": provider_by_method.get(method, 0) - ledger_by_method.get(method, 0),
            }
            for method in methods
        },
        "onlyInLedger": sorted(set(ledger_refs) - set(provider_refs))[:50],
        "onlyAtProvider": sorted(set(provider_refs) - set(ledger_refs))[:50],
    }
    ledger_total, provider_total = sum(ledger_by_method.values()), sum(provider_by_method.values())
    mismatch = any(entry["difference"] for entry in details["byMethod"].values()) or bool(
        details["onlyInLedger"] or details["onlyAtProvider"]
    )
    report, _created = ReconciliationReport.objects.get_or_create(
        date=day,
        provider=provider.code,
        defaults={
            "ledger_total": ledger_total,
            "provider_total": provider_total,
            "difference": provider_total - ledger_total,
            "details": details,
            "status": ReconciliationReport.Status.MISMATCH
            if mismatch
            else ReconciliationReport.Status.OK,
        },
    )
    if report.status == ReconciliationReport.Status.MISMATCH:
        logger.critical("payment.reconciliation.mismatch")
        audit.record(
            "payment.reconciliation_mismatch",
            "payments.ReconciliationReport",
            str(report.pk),
            after={"date": day.isoformat(), "difference": report.difference},
        )
        for admin_id in User.objects.filter(
            platform_role=User.Role.ADMIN, status=User.Status.ACTIVE
        ).values_list("id", flat=True):
            notifications.notify(
                admin_id,
                type="RECONCILIATION_MISMATCH",
                title="Écart de réconciliation",
                body=(
                    f"Le {day:%d/%m/%Y}, le registre et l'agrégateur diffèrent de "
                    f"{_fcfa(report.difference)} FCFA. Voir le rapport dans le back-office."
                ),
                data={"screen": "admin", "path": "/admin/payments/reconciliationreport/"},
            )
    return report
