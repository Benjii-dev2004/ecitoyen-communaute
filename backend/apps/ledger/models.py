"""B4.4 et B5 — registre comptable en partie double, en ajout seul.

Le solde d'un compte n'est jamais stocké : c'est toujours la somme de ses lignes (vue SQL
`ledger_account_balance`). Seul `apps.ledger.services` écrit des transactions et des lignes ;
les déclencheurs de la migration 0002 interdisent en plus toute modification ou suppression.
"""

from contextvars import ContextVar
from typing import Any

from django.conf import settings
from django.db import models
from django.utils import timezone

from apps.core.models import UUIDModel

# Comptes « monde extérieur » et plateforme : un seul de chaque, créés par migration de données.
SYSTEM_TYPES = ("EXTERNAL_DONORS", "EXTERNAL_PAYEES", "PAYMENT_FEES", "PLATFORM")
# Comptes de la communauté : leur solde ne peut jamais devenir négatif (B5).
GUARDED_TYPES = ("QUARTIER_COFFRE", "PROJECT")
# Types de transaction dont le motif est obligatoire.
REASON_REQUIRED = ("REFUND", "ADJUSTMENT")

# Vrai uniquement pendant une écriture faite par le service du registre.
ledger_writer: ContextVar[bool] = ContextVar("ledger_writer", default=False)


class LedgerWriteForbidden(Exception):
    """Écriture du registre hors du service, modification ou suppression : toujours refusée."""


class AppendOnlyModel(models.Model):
    """Ligne écrite une fois par le service du registre, puis jamais modifiée ni supprimée."""

    class Meta:
        abstract = True

    def save(self, *args: Any, **kwargs: Any) -> None:
        if not self._state.adding:
            raise LedgerWriteForbidden("Le registre est en ajout seul : aucune modification.")
        if not ledger_writer.get():
            raise LedgerWriteForbidden("Seul le service du registre écrit dans le registre.")
        super().save(*args, **kwargs)

    def delete(self, *args: Any, **kwargs: Any) -> tuple[int, dict[str, int]]:
        raise LedgerWriteForbidden("Le registre est en ajout seul : aucune suppression.")


class LedgerAccount(UUIDModel):
    class Type(models.TextChoices):
        QUARTIER_COFFRE = "QUARTIER_COFFRE", "Coffre du quartier"
        PROJECT = "PROJECT", "Projet"
        EXTERNAL_DONORS = "EXTERNAL_DONORS", "Donateurs (extérieur)"
        EXTERNAL_PAYEES = "EXTERNAL_PAYEES", "Fournisseurs (extérieur)"
        PAYMENT_FEES = "PAYMENT_FEES", "Frais de paiement"
        PLATFORM = "PLATFORM", "Plateforme"

    type = models.CharField("type", max_length=16, choices=Type.choices)
    name = models.CharField("nom", max_length=160)
    quartier = models.ForeignKey(
        "geo.Quartier",
        verbose_name="quartier",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="ledger_accounts",
    )
    project = models.ForeignKey(
        "projects.Project",
        verbose_name="projet",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="ledger_accounts",
    )
    currency = models.CharField("devise", max_length=3, default="XOF", editable=False)
    created_at = models.DateTimeField("ouvert le", default=timezone.now, editable=False)

    class Meta:
        db_table = "ledger_account"
        verbose_name = "compte du registre"
        verbose_name_plural = "comptes du registre"
        constraints = [
            models.UniqueConstraint(
                fields=["quartier"],
                condition=models.Q(type="QUARTIER_COFFRE"),
                name="ledger_one_coffre_per_quartier",
            ),
            models.UniqueConstraint(
                fields=["project"],
                condition=models.Q(type="PROJECT"),
                name="ledger_one_account_per_project",
            ),
            models.UniqueConstraint(
                fields=["type"],
                condition=models.Q(type__in=SYSTEM_TYPES),
                name="ledger_one_system_account_per_type",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(type="QUARTIER_COFFRE", quartier__isnull=False, project__isnull=True)
                    | models.Q(type="PROJECT", project__isnull=False, quartier__isnull=True)
                    | models.Q(type__in=SYSTEM_TYPES, quartier__isnull=True, project__isnull=True)
                ),
                name="ledger_account_owner_matches_type",
            ),
            models.CheckConstraint(
                condition=models.Q(currency="XOF"), name="ledger_account_currency_xof"
            ),
        ]

    def __str__(self) -> str:
        return self.name


class LedgerTransaction(AppendOnlyModel, UUIDModel):
    class Type(models.TextChoices):
        DONATION = "DONATION", "Don"
        PAYMENT_FEE = "PAYMENT_FEE", "Frais de paiement"
        PLATFORM_CONTRIBUTION = "PLATFORM_CONTRIBUTION", "Contribution à la plateforme"
        MATCHING = "MATCHING", "Doublement"
        PROJECT_ALLOCATION = "PROJECT_ALLOCATION", "Allocation à un projet"
        PROJECT_RELEASE = "PROJECT_RELEASE", "Reliquat de projet"
        EXPENSE_PAYOUT = "EXPENSE_PAYOUT", "Paiement d'une dépense"
        REFUND = "REFUND", "Remboursement"
        ADJUSTMENT = "ADJUSTMENT", "Ajustement"

    seq = models.PositiveBigIntegerField("numéro", unique=True)
    type = models.CharField("type", max_length=24, choices=Type.choices)
    description = models.CharField("libellé public", max_length=255)
    reason = models.TextField("motif", blank=True)
    donation = models.ForeignKey(
        "payments.Donation",
        verbose_name="don",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="ledger_transactions",
    )
    expense = models.ForeignKey(
        "expenses.Expense",
        verbose_name="dépense",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="ledger_transactions",
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="enregistrée par",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="+",
    )
    prev_hash = models.CharField("empreinte précédente", max_length=64, blank=True)
    hash = models.CharField("empreinte", max_length=64, unique=True)
    created_at = models.DateTimeField("enregistrée le", default=timezone.now, editable=False)

    class Meta:
        db_table = "ledger_transaction"
        verbose_name = "transaction du registre"
        verbose_name_plural = "transactions du registre"
        ordering = ["-seq"]
        constraints = [
            models.CheckConstraint(
                condition=~models.Q(type__in=REASON_REQUIRED) | ~models.Q(reason=""),
                name="ledger_reason_for_refund_and_adjustment",
            ),
            models.CheckConstraint(condition=models.Q(seq__gte=1), name="ledger_seq_from_1"),
        ]

    def __str__(self) -> str:
        return f"n° {self.seq} — {self.get_type_display()}"


class LedgerLine(AppendOnlyModel):
    """Mouvement signé : positif, l'argent entre sur le compte ; négatif, il en sort."""

    id = models.BigAutoField(primary_key=True)
    transaction = models.ForeignKey(
        LedgerTransaction,
        verbose_name="transaction",
        on_delete=models.PROTECT,
        related_name="lines",
    )
    account = models.ForeignKey(
        LedgerAccount, verbose_name="compte", on_delete=models.PROTECT, related_name="lines"
    )
    amount = models.BigIntegerField("montant (FCFA)")

    class Meta:
        db_table = "ledger_line"
        verbose_name = "ligne du registre"
        verbose_name_plural = "lignes du registre"
        constraints = [
            models.CheckConstraint(condition=~models.Q(amount=0), name="ledger_line_amount_not_0")
        ]

    def __str__(self) -> str:
        return f"{self.account} : {self.amount:+d} FCFA"


class AccountBalance(models.Model):
    """Lecture de la vue SQL des soldes (somme des lignes de chaque compte). Jamais écrite."""

    account = models.OneToOneField(
        LedgerAccount,
        verbose_name="compte",
        on_delete=models.DO_NOTHING,
        primary_key=True,
        db_column="account_id",
        related_name="balance",
    )
    balance = models.BigIntegerField("solde (FCFA)")
    lines_count = models.BigIntegerField("nombre de lignes")

    class Meta:
        managed = False
        db_table = "ledger_account_balance"
        verbose_name = "solde"
        verbose_name_plural = "soldes"

    def __str__(self) -> str:
        return f"{self.account} : {self.balance} FCFA"
