"""B5 — seule porte d'entrée du registre comptable.

Aucun autre code n'écrit une transaction ou une ligne. Chaque écriture :
1. contrôle les lignes (au moins 2, aucune à zéro, somme nulle, motif si REFUND ou ADJUSTMENT) ;
2. prend le verrou consultatif global de PostgreSQL pour la transaction en cours ;
3. refuse tout solde négatif sur un coffre ou un projet (`INSUFFICIENT_FUNDS`) ;
4. numérote sans trou (`seq`) et chaîne les empreintes SHA-256.
L'appelant ouvre la transaction de base de données qui porte aussi le changement d'état métier ;
`record_transaction` s'y inscrit (B23 : registre et état métier dans la même transaction).
"""

import hashlib
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID

from django.db import connection, transaction
from django.db.models import Sum
from django.utils import timezone

from apps.ledger.models import (
    GUARDED_TYPES,
    REASON_REQUIRED,
    LedgerAccount,
    LedgerLine,
    LedgerTransaction,
    ledger_writer,
)

# Clé du verrou consultatif global du registre (entier 64 bits arbitraire et fixe).
LEDGER_LOCK_KEY = 7_221_004_311


class LedgerError(Exception):
    code = "LEDGER_INVALID"


class InsufficientFunds(LedgerError):
    code = "INSUFFICIENT_FUNDS"


@dataclass(frozen=True)
class Movement:
    """Mouvement sur un compte : positif, l'argent entre ; négatif, il sort."""

    account: LedgerAccount
    amount: int


def compute_hash(
    prev_hash: str, seq: int, type_: str, created_at: datetime, lines: Sequence[tuple[str, int]]
) -> str:
    """SHA-256 de : empreinte précédente, numéro, type, date ISO 8601 UTC, puis les lignes
    triées par identifiant de compte (« identifiant:montant »), séparés par « | »."""
    parts = [prev_hash, str(seq), type_, created_at.astimezone(UTC).isoformat()]
    parts += [f"{account_id}:{amount}" for account_id, amount in sorted(lines)]
    return hashlib.sha256("|".join(parts).encode()).hexdigest()


def _validate(type_: str, movements: Sequence[Movement], reason: str) -> None:
    if type_ not in LedgerTransaction.Type.values:
        raise LedgerError(f"Type de transaction inconnu : {type_}.")
    if len(movements) < 2:
        raise LedgerError("Une transaction du registre compte au moins deux lignes.")
    for movement in movements:
        # bool est un int en Python : il est refusé comme tout montant non entier.
        if type(movement.amount) is not int:
            raise LedgerError("Les montants sont des entiers en FCFA.")
        if movement.amount == 0:
            raise LedgerError("Aucune ligne du registre ne peut valoir zéro.")
    if sum(movement.amount for movement in movements) != 0:
        raise LedgerError("La somme des lignes d'une transaction doit être nulle.")
    if len({movement.account.pk for movement in movements}) != len(movements):
        raise LedgerError("Un compte apparaît au plus une fois par transaction.")
    if type_ in REASON_REQUIRED and not reason.strip():
        raise LedgerError("Un motif est obligatoire pour un remboursement ou un ajustement.")


def balance_of(account: LedgerAccount) -> int:
    """Solde d'un compte : toujours la somme de ses lignes, jamais une valeur stockée."""
    total = LedgerLine.objects.filter(account=account).aggregate(total=Sum("amount"))["total"]
    return int(total or 0)


def record_transaction(
    *,
    type: str,
    description: str,
    movements: Sequence[Movement],
    reason: str = "",
    donation_id: UUID | None = None,
    expense_id: UUID | None = None,
    created_by_id: UUID | None = None,
) -> LedgerTransaction:
    _validate(type, movements, reason)
    with transaction.atomic():
        with connection.cursor() as cursor:
            cursor.execute("SELECT pg_advisory_xact_lock(%s)", [LEDGER_LOCK_KEY])
        for movement in movements:
            guarded = movement.account.type in GUARDED_TYPES and movement.amount < 0
            if guarded and balance_of(movement.account) + movement.amount < 0:
                raise InsufficientFunds(f"Solde insuffisant sur « {movement.account} ».")
        last = LedgerTransaction.objects.order_by("-seq").only("seq", "hash").first()
        seq = last.seq + 1 if last else 1
        prev_hash = last.hash if last else ""
        created_at = timezone.now()
        entry = LedgerTransaction(
            seq=seq,
            type=type,
            description=description,
            reason=reason,
            donation_id=donation_id,
            expense_id=expense_id,
            created_by_id=created_by_id,
            prev_hash=prev_hash,
            created_at=created_at,
            hash=compute_hash(
                prev_hash,
                seq,
                type,
                created_at,
                [(str(movement.account.pk), movement.amount) for movement in movements],
            ),
        )
        token = ledger_writer.set(True)
        try:
            entry.save()
            for movement in movements:
                LedgerLine(
                    transaction=entry, account=movement.account, amount=movement.amount
                ).save()
        finally:
            ledger_writer.reset(token)
    return entry


def open_account(
    account_type: str,
    name: str,
    *,
    quartier_id: UUID | None = None,
    project_id: UUID | None = None,
) -> LedgerAccount:
    """Ouvre le coffre d'un quartier ou le compte d'un projet (un seul de chaque, B4.4)."""
    owner: dict[str, UUID] = {}
    if quartier_id is not None:
        owner["quartier_id"] = quartier_id
    if project_id is not None:
        owner["project_id"] = project_id
    account, _ = LedgerAccount.objects.get_or_create(
        type=account_type, defaults={"name": name}, **owner
    )
    return account


def system_account(account_type: str) -> LedgerAccount:
    """Compte système créé par la migration de données 0004 (B21)."""
    return LedgerAccount.objects.get(type=account_type)
