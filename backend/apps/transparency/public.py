"""TRA-01 à TRA-04 — registre public, totaux de la plateforme, empreintes et confiance.

Tout est lu dans le registre (RG-TRA-02) : aucun solde n'est saisi ni stocké. Rien de personnel :
les donateurs apparaissent sous un nom masqué ou « anonyme », jamais avec leur numéro (RG-DON-05).
"""

from dataclasses import dataclass
from datetime import datetime
from typing import Any
from uuid import UUID

from django.core.cache import cache
from django.db.models import F, Q, Sum
from django.utils import timezone
from django.utils.translation import gettext as _

from apps.core.errors import ApiError
from apps.core.pagination import DEFAULT_LIMIT, MAX_LIMIT, decode_cursor, encode_cursor
from apps.expenses.models import Expense
from apps.geo import services as geo
from apps.ledger import services as ledger
from apps.ledger.models import GUARDED_TYPES, LedgerAccount, LedgerLine, LedgerTransaction
from apps.payments.models import Donation
from apps.payments.services import public_donor
from apps.projects.models import Project
from apps.transparency.models import DailyDigest

SUMMARY_CACHE_KEY = "transparency:summary:v1"
SUMMARY_CACHE_SECONDS = 60
# Format public de l'empreinte (B5, DEC-034), affiché avec les empreintes quotidiennes.
HASH_FORMAT = (
    "SHA-256 de : empreinte précédente | numéro | type | date ISO 8601 UTC | lignes triées par "
    "compte « identifiant:montant », séparés par « | »."
)


@dataclass(frozen=True)
class PublicEntry:
    seq: int
    created_at: datetime
    type: str
    description: str
    amount: int
    balance_after: int
    donation_ref: str | None
    donor_display: str | None
    expense_id: UUID | None


@dataclass(frozen=True)
class LedgerPage:
    balance: int
    items: list[PublicEntry]
    next_cursor: str | None


def _coffre(quartier_id: UUID) -> LedgerAccount | None:
    return LedgerAccount.objects.filter(
        type=LedgerAccount.Type.QUARTIER_COFFRE, quartier_id=quartier_id
    ).first()


def _project_account(project_id: UUID) -> LedgerAccount | None:
    return LedgerAccount.objects.filter(
        type=LedgerAccount.Type.PROJECT, project_id=project_id
    ).first()


def public_ledger(
    account: LedgerAccount | None, cursor: str | None, limit: int | None
) -> LedgerPage:
    """Mouvements d'un coffre ou d'un projet, du plus récent au plus ancien, avec le solde après
    chaque mouvement (toujours recalculé à partir du registre)."""
    if account is None:
        return LedgerPage(0, [], None)
    size = min(max(limit or DEFAULT_LIMIT, 1), MAX_LIMIT)
    lines = (
        LedgerLine.objects.filter(account=account)
        .select_related("transaction__donation")
        .order_by("-transaction__seq")
    )
    if cursor:
        (before,) = decode_cursor(cursor, 1)
        if not before.isdigit():
            raise ApiError("VALIDATION_ERROR", _("Cette page n’existe plus."), 422)
        lines = lines.filter(transaction__seq__lt=int(before))
    rows = list(lines[: size + 1])
    has_more = len(rows) > size
    rows = rows[:size]
    running = 0
    if rows:
        running = int(
            LedgerLine.objects.filter(
                account=account, transaction__seq__lte=rows[0].transaction.seq
            ).aggregate(total=Sum("amount"))["total"]
            or 0
        )
    items = []
    for line in rows:
        entry = line.transaction
        donation = entry.donation
        items.append(
            PublicEntry(
                seq=entry.seq,
                created_at=entry.created_at,
                type=entry.type,
                description=entry.description,
                amount=line.amount,
                balance_after=running,
                donation_ref=donation.short_ref if donation else None,
                donor_display=public_donor(donation)
                if donation and entry.type == "DONATION"
                else None,
                expense_id=entry.expense_id,
            )
        )
        running -= line.amount
    next_cursor = encode_cursor([rows[-1].transaction.seq]) if has_more and rows else None
    return LedgerPage(ledger.balance_of(account), items, next_cursor)


def quartier_ledger(quartier_id: UUID, cursor: str | None, limit: int | None) -> LedgerPage:
    geo.get_visible(quartier_id)
    return public_ledger(_coffre(quartier_id), cursor, limit)


def project_ledger(project_id: UUID, cursor: str | None, limit: int | None) -> LedgerPage:
    if not Project.objects.filter(pk=project_id, quartier__is_active=True).exists():
        raise ApiError("NOT_FOUND", _("Ce projet est introuvable."), 404)
    return public_ledger(_project_account(project_id), cursor, limit)


@dataclass(frozen=True)
class Summary:
    collected: int
    refunded: int
    spent: int
    in_funds: int
    payment_fees: int
    platform_contributions: int
    donations_count: int
    quartiers_count: int
    transactions_count: int
    last_digest: DailyDigest | None


def _sum(queryset: Any) -> int:
    return int(queryset.aggregate(total=Sum("amount"))["total"] or 0)


def _build_summary() -> Summary:
    guarded = LedgerLine.objects.filter(account__type__in=GUARDED_TYPES)
    return Summary(
        collected=_sum(
            guarded.filter(transaction__type__in=["DONATION", "MATCHING"], amount__gt=0)
        ),
        refunded=-_sum(guarded.filter(transaction__type="REFUND", amount__lt=0)),
        spent=_sum(
            LedgerLine.objects.filter(
                account__type=LedgerAccount.Type.EXTERNAL_PAYEES, amount__gt=0
            )
        ),
        in_funds=_sum(guarded),
        payment_fees=_sum(LedgerLine.objects.filter(account__type=LedgerAccount.Type.PAYMENT_FEES)),
        platform_contributions=_sum(
            LedgerLine.objects.filter(account__type=LedgerAccount.Type.PLATFORM)
        ),
        donations_count=Donation.objects.filter(
            status__in=[Donation.Status.SUCCEEDED, Donation.Status.REFUNDED]
        ).count(),
        quartiers_count=LedgerAccount.objects.filter(
            type=LedgerAccount.Type.QUARTIER_COFFRE, quartier__is_active=True
        ).count(),
        transactions_count=LedgerTransaction.objects.count(),
        last_digest=DailyDigest.objects.order_by("-date").first(),
    )


def summary() -> Summary:
    """TRA-02 — collecté, remboursé, dépensé, en caisse, frais, contributions (cache 60 s, B14)."""
    cached = cache.get(SUMMARY_CACHE_KEY)
    if isinstance(cached, Summary):
        return cached
    result = _build_summary()
    cache.set(SUMMARY_CACHE_KEY, result, SUMMARY_CACHE_SECONDS)
    return result


def digests(limit: int) -> list[DailyDigest]:
    """TRA-04 — dernières empreintes quotidiennes publiées."""
    return list(DailyDigest.objects.order_by("-date")[: min(max(limit, 1), 90)])


@dataclass(frozen=True)
class Trust:
    paid_expenses: int
    justified_on_time_percent: int | None
    average_justification_days: float | None
    flagged_count: int


def trust(quartier_id: UUID) -> Trust:
    """TRA-03 — dépenses justifiées à temps, délai moyen de justification, dépenses signalées."""
    geo.get_visible(quartier_id)
    paid = Expense.objects.filter(
        quartier_id=quartier_id,
        status__in=[Expense.Status.PAID, Expense.Status.JUSTIFIED, Expense.Status.FLAGGED],
    )
    now = timezone.now()
    due = paid.filter(Q(justification_due_at__lte=now) | Q(justified_at__isnull=False))
    due_count = due.count()
    on_time = due.filter(
        justified_at__isnull=False, justified_at__lte=F("justification_due_at")
    ).count()
    delays = [
        (justified - paid_at).total_seconds() / 86400
        for paid_at, justified in paid.filter(
            justified_at__isnull=False, paid_at__isnull=False
        ).values_list("paid_at", "justified_at")
        if paid_at is not None and justified is not None
    ]
    return Trust(
        paid_expenses=paid.count(),
        justified_on_time_percent=round(100 * on_time / due_count) if due_count else None,
        average_justification_days=round(sum(delays) / len(delays), 1) if delays else None,
        flagged_count=paid.filter(
            Q(status=Expense.Status.FLAGGED) | Q(flagged_at__isnull=False)
        ).count(),
    )
