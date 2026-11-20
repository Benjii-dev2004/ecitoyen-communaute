from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import Field

from apps.core.schemas import ApiSchema
from apps.geo.schemas import QuartierRef
from apps.ledger.models import LedgerTransaction
from apps.payments.models import Donation
from apps.payments.services import Estimate, public_donor

PaymentMethod = Literal["AIRTEL_MONEY", "MOOV_MONEY", "ZAMANI_CASH", "CARD"]
DonationStatus = Literal["PENDING", "SUCCEEDED", "FAILED", "EXPIRED", "REFUNDED", "CANCELLED"]


class ProjectRef(ApiSchema):
    id: UUID
    slug: str
    title: str


def _quartier(donation: Donation) -> QuartierRef:
    quartier = donation.quartier
    return QuartierRef(id=quartier.id, slug=quartier.slug, name=quartier.name)


def _project(donation: Donation) -> ProjectRef | None:
    project = donation.project
    return ProjectRef(id=project.id, slug=project.slug, title=project.title) if project else None


class DonationIn(ApiSchema):
    quartier_id: UUID | None = None
    project_id: UUID | None = None
    amount: int = Field(gt=0, le=100_000_000, description="Montant destiné au quartier (FCFA).")
    method: PaymentMethod
    phone: str = Field("", max_length=24, description="Numéro qui paie (mobile money).")
    donor_name: str = Field("", max_length=120)
    is_anonymous: bool = False
    cover_fees: bool = False
    platform_tip: int = Field(0, ge=0, description="Contribution facultative à la plateforme.")


class DonationOut(ApiSchema):
    id: UUID
    short_ref: str
    status: DonationStatus
    amount: int
    fee_amount: int = Field(description="Frais estimés, puis frais réels après confirmation.")
    platform_tip: int
    total_charged: int
    cover_fees: bool
    method: PaymentMethod
    quartier: QuartierRef
    project: ProjectRef | None
    instruction: Literal["VALIDATE_ON_PHONE", "REDIRECT"]
    payment_url: str | None
    simulated: bool = Field(description="Paiement simulé (développement et recette).")
    created_at: datetime

    @classmethod
    def of(cls, donation: Donation) -> "DonationOut":
        return cls(
            id=donation.id,
            short_ref=donation.short_ref,
            status=donation.status,  # type: ignore[arg-type]
            amount=donation.amount,
            fee_amount=donation.fee_amount,
            platform_tip=donation.platform_tip,
            total_charged=donation.total_charged,
            cover_fees=donation.cover_fees,
            method=donation.method,  # type: ignore[arg-type]
            quartier=_quartier(donation),
            project=_project(donation),
            instruction="VALIDATE_ON_PHONE" if donation.method != "CARD" else "REDIRECT",
            payment_url=None,
            simulated=donation.provider == "mock",
            created_at=donation.created_at,
        )


class DonationStatusOut(ApiSchema):
    """B10 — statut public d'un don : montant et statut uniquement."""

    id: UUID
    status: DonationStatus
    amount: int


class LedgerEntryRef(ApiSchema):
    seq: int
    type: str
    hash: str
    created_at: datetime


class ReceiptOut(ApiSchema):
    short_ref: str
    status: DonationStatus
    amount: int
    fee_amount: int
    platform_tip: int
    total_charged: int
    cover_fees: bool
    method: PaymentMethod
    quartier: QuartierRef
    project: ProjectRef | None
    donor_display: str | None = Field(description="Nom masqué (« A*** M*** ») ou null si anonyme.")
    created_at: datetime
    confirmed_at: datetime | None
    ledger: list[LedgerEntryRef]

    @classmethod
    def of(cls, donation: Donation, entries: list[LedgerTransaction]) -> "ReceiptOut":
        return cls(
            short_ref=donation.short_ref,
            status=donation.status,  # type: ignore[arg-type]
            amount=donation.amount,
            fee_amount=donation.fee_amount,
            platform_tip=donation.platform_tip,
            total_charged=donation.total_charged,
            cover_fees=donation.cover_fees,
            method=donation.method,  # type: ignore[arg-type]
            quartier=_quartier(donation),
            project=_project(donation),
            donor_display=public_donor(donation),
            created_at=donation.created_at,
            confirmed_at=donation.confirmed_at,
            ledger=[
                LedgerEntryRef(seq=e.seq, type=e.type, hash=e.hash, created_at=e.created_at)
                for e in entries
            ],
        )


class EstimateOut(ApiSchema):
    amount: int
    fee: int
    platform_tip: int
    total: int = Field(description="Montant débité au donateur.")
    credited: int = Field(description="Montant estimé qui arrive au coffre ou au projet.")

    @classmethod
    def of(cls, figures: Estimate) -> "EstimateOut":
        return cls(
            amount=figures.amount,
            fee=figures.fee,
            platform_tip=figures.platform_tip,
            total=figures.total,
            credited=figures.credited,
        )


class MyDonationOut(ApiSchema):
    id: UUID
    short_ref: str
    status: DonationStatus
    amount: int
    total_charged: int
    quartier: QuartierRef
    project: ProjectRef | None
    created_at: datetime
    confirmed_at: datetime | None

    @classmethod
    def of(cls, donation: Donation) -> "MyDonationOut":
        return cls(
            id=donation.id,
            short_ref=donation.short_ref,
            status=donation.status,  # type: ignore[arg-type]
            amount=donation.amount,
            total_charged=donation.total_charged,
            quartier=_quartier(donation),
            project=_project(donation),
            created_at=donation.created_at,
            confirmed_at=donation.confirmed_at,
        )


class WebhookOut(ApiSchema):
    result: Literal["processed", "duplicate", "unknown"]
