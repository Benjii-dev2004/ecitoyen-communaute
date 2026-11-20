from datetime import date, datetime
from uuid import UUID

from pydantic import Field

from apps.core.schemas import ApiSchema
from apps.transparency.models import DailyDigest
from apps.transparency.public import LedgerPage, Summary, Trust


class LedgerEntryOut(ApiSchema):
    seq: int
    created_at: datetime
    type: str = Field(
        description="DONATION, PAYMENT_FEE, PROJECT_ALLOCATION, EXPENSE_PAYOUT, REFUND…"
    )
    description: str
    amount: int = Field(description="Positif : l'argent entre ; négatif : il sort (FCFA).")
    balance_after: int
    donation_ref: str | None = Field(description="Référence du reçu, pour un don.")
    donor_display: str | None = Field(description="Nom masqué du donateur, ou null (anonyme).")
    expense_id: UUID | None


class LedgerPageOut(ApiSchema):
    balance: int
    items: list[LedgerEntryOut]
    next_cursor: str | None

    @classmethod
    def of(cls, page: LedgerPage) -> "LedgerPageOut":
        return cls(
            balance=page.balance,
            items=[
                LedgerEntryOut(
                    seq=item.seq,
                    created_at=item.created_at,
                    type=item.type,
                    description=item.description,
                    amount=item.amount,
                    balance_after=item.balance_after,
                    donation_ref=item.donation_ref,
                    donor_display=item.donor_display,
                    expense_id=item.expense_id,
                )
                for item in page.items
            ],
            next_cursor=page.next_cursor,
        )


class DigestOut(ApiSchema):
    date: date
    last_seq: int
    last_hash: str
    transactions_count: int

    @classmethod
    def of(cls, digest: DailyDigest) -> "DigestOut":
        return cls(
            date=digest.date,
            last_seq=digest.last_seq,
            last_hash=digest.last_hash,
            transactions_count=digest.transactions_count,
        )


class DigestListOut(ApiSchema):
    hash_format: str
    items: list[DigestOut]


class SummaryOut(ApiSchema):
    collected: int = Field(description="Dons reçus par les coffres et les projets (FCFA).")
    refunded: int
    spent: int = Field(description="Payé aux fournisseurs (FCFA).")
    in_funds: int = Field(description="En caisse : somme des coffres et des projets (FCFA).")
    payment_fees: int
    platform_contributions: int
    donations_count: int
    quartiers_count: int
    transactions_count: int
    last_digest: DigestOut | None

    @classmethod
    def of(cls, summary: Summary) -> "SummaryOut":
        return cls(
            collected=summary.collected,
            refunded=summary.refunded,
            spent=summary.spent,
            in_funds=summary.in_funds,
            payment_fees=summary.payment_fees,
            platform_contributions=summary.platform_contributions,
            donations_count=summary.donations_count,
            quartiers_count=summary.quartiers_count,
            transactions_count=summary.transactions_count,
            last_digest=DigestOut.of(summary.last_digest) if summary.last_digest else None,
        )


class TrustOut(ApiSchema):
    paid_expenses: int
    justified_on_time_percent: int | None
    average_justification_days: float | None
    flagged_count: int

    @classmethod
    def of(cls, trust: Trust) -> "TrustOut":
        return cls(
            paid_expenses=trust.paid_expenses,
            justified_on_time_percent=trust.justified_on_time_percent,
            average_justification_days=trust.average_justification_days,
            flagged_count=trust.flagged_count,
        )
