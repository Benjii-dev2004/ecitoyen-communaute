"""B5 — contrôle d'intégrité du registre : tout est recalculé à partir des lignes.

Pour chaque transaction, dans l'ordre des numéros :
- numérotation sans trou (`seq` = précédent + 1) ;
- chaînage (`prev_hash` = empreinte de la précédente) ;
- au moins deux lignes, aucune à zéro, somme nulle ;
- empreinte recalculée identique à l'empreinte enregistrée.
Puis : aucun coffre ni projet en solde négatif, et chaque empreinte quotidienne déjà publiée
correspond toujours à la transaction qu'elle désignait (ancrage public, TRA-04).
Lecture seule : aucun numéro de téléphone, nom ou montant n'apparaît dans le rapport.
"""

from collections import defaultdict
from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import datetime
from uuid import UUID

from django.db.models import QuerySet

from apps.ledger.models import GUARDED_TYPES, AccountBalance, LedgerLine, LedgerTransaction
from apps.ledger.services import compute_hash

BATCH_SIZE = 2000
MAX_ANOMALIES = 100


@dataclass(frozen=True)
class Anomaly:
    code: str
    seq: int | None = None

    def __str__(self) -> str:
        return self.code if self.seq is None else f"{self.code} (n° {self.seq})"


@dataclass
class IntegrityReport:
    checked: int = 0
    last_seq: int = 0
    last_hash: str = ""
    anomalies: list[Anomaly] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.anomalies

    def flag(self, code: str, seq: int | None = None) -> None:
        if len(self.anomalies) < MAX_ANOMALIES:
            self.anomalies.append(Anomaly(code, seq))


def _batches(queryset: QuerySet[LedgerTransaction]) -> Iterator[list[LedgerTransaction]]:
    """Par paquets ordonnés sur `seq` : mémoire bornée quelle que soit la taille du registre."""
    after = 0
    while True:
        batch = list(queryset.filter(seq__gt=after).order_by("seq")[:BATCH_SIZE])
        if not batch:
            return
        yield batch
        after = batch[-1].seq


def _lines(ids: list[UUID]) -> dict[UUID, list[tuple[str, int]]]:
    grouped: dict[UUID, list[tuple[str, int]]] = defaultdict(list)
    rows = LedgerLine.objects.filter(transaction_id__in=ids).values_list(
        "transaction_id", "account_id", "amount"
    )
    for transaction_id, account_id, amount in rows:
        grouped[transaction_id].append((str(account_id), amount))
    return grouped


def verify_chain(until: datetime | None = None) -> IntegrityReport:
    """Recalcule la chaîne (jusqu'à `until` exclu si précisé) et renvoie le rapport."""
    report = IntegrityReport()
    queryset = LedgerTransaction.objects.only(
        "id", "seq", "type", "prev_hash", "hash", "created_at"
    )
    if until is not None:
        queryset = queryset.filter(created_at__lt=until)
    expected_seq, prev_hash = 1, ""
    for batch in _batches(queryset):
        lines = _lines([entry.id for entry in batch])
        for entry in batch:
            entry_lines = lines.get(entry.id, [])
            if entry.seq != expected_seq:
                report.flag("SEQ_GAP", entry.seq)
            if entry.prev_hash != prev_hash:
                report.flag("BROKEN_LINK", entry.seq)
            if len(entry_lines) < 2:
                report.flag("TOO_FEW_LINES", entry.seq)
            if any(amount == 0 for _, amount in entry_lines):
                report.flag("ZERO_LINE", entry.seq)
            if sum(amount for _, amount in entry_lines) != 0:
                report.flag("UNBALANCED", entry.seq)
            recomputed = compute_hash(
                entry.prev_hash, entry.seq, entry.type, entry.created_at, entry_lines
            )
            if recomputed != entry.hash:
                report.flag("HASH_MISMATCH", entry.seq)
            report.checked += 1
            report.last_seq, report.last_hash = entry.seq, entry.hash
            expected_seq, prev_hash = entry.seq + 1, entry.hash
    return report


def verify_balances(report: IntegrityReport) -> None:
    """B5 — un coffre ou un projet n'est jamais en solde négatif."""
    negative = AccountBalance.objects.filter(account__type__in=GUARDED_TYPES, balance__lt=0)
    for _ in negative:
        report.flag("NEGATIVE_BALANCE")


def verify_published(report: IntegrityReport, published: list[tuple[int, str]]) -> None:
    """Chaque empreinte publiée (n°, empreinte) doit toujours désigner la même transaction."""
    by_seq = dict(
        LedgerTransaction.objects.filter(seq__in=[seq for seq, _ in published if seq]).values_list(
            "seq", "hash"
        )
    )
    for seq, digest in published:
        if seq and by_seq.get(seq) != digest:
            report.flag("DIGEST_MISMATCH", seq)


def full_check(published: list[tuple[int, str]] | None = None) -> IntegrityReport:
    report = verify_chain()
    verify_balances(report)
    verify_published(report, published or [])
    return report
