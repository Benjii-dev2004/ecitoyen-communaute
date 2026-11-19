from django.conf import settings
from django.db import models
from django.utils import timezone

from apps.core.models import UUIDModel
from apps.users.models import phone_validator


class Expense(UUIDModel):
    """B4.7 — demande de dépense ; payée seulement après validations (et vote au-delà du seuil)."""

    class PayoutMethod(models.TextChoices):
        MOBILE_MONEY = "MOBILE_MONEY", "Mobile money"
        CASH_WITHDRAWAL = "CASH_WITHDRAWAL", "Retrait en espèces"

    class Status(models.TextChoices):
        PENDING_APPROVAL = "PENDING_APPROVAL", "En attente de validation"
        APPROVED = "APPROVED", "Validée"
        REJECTED = "REJECTED", "Refusée"
        EXPIRED = "EXPIRED", "Expirée"
        PAID = "PAID", "Payée"
        JUSTIFIED = "JUSTIFIED", "Justifiée"
        FLAGGED = "FLAGGED", "Signalée"

    quartier = models.ForeignKey(
        "geo.Quartier", verbose_name="quartier", on_delete=models.PROTECT, related_name="expenses"
    )
    project = models.ForeignKey(
        "projects.Project",
        verbose_name="projet",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="expenses",
    )
    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="demandée par",
        on_delete=models.PROTECT,
        related_name="expenses_requested",
    )
    amount = models.BigIntegerField("montant (FCFA)")
    purpose = models.CharField("objet", max_length=255)
    supplier_name = models.CharField("fournisseur", max_length=120)
    supplier_phone = models.CharField(
        "téléphone du fournisseur", max_length=16, blank=True, validators=[phone_validator]
    )
    payout_method = models.CharField(
        "mode de paiement", max_length=16, choices=PayoutMethod.choices
    )
    cash_reason = models.TextField("motif du retrait en espèces", blank=True)
    status = models.CharField(
        "statut", max_length=16, choices=Status.choices, default=Status.PENDING_APPROVAL
    )
    poll = models.ForeignKey(
        "polls.Poll",
        verbose_name="vote",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="+",
    )
    approved_at = models.DateTimeField("validée le", null=True, blank=True)
    paid_at = models.DateTimeField("payée le", null=True, blank=True)
    justification_due_at = models.DateTimeField("justificatifs attendus le", null=True, blank=True)
    justified_at = models.DateTimeField("justifiée le", null=True, blank=True)
    flagged_at = models.DateTimeField("signalée le", null=True, blank=True)
    created_at = models.DateTimeField("demandée le", default=timezone.now, editable=False)
    updated_at = models.DateTimeField("modifiée le", auto_now=True)

    class Meta:
        verbose_name = "dépense"
        verbose_name_plural = "dépenses"
        constraints = [
            models.CheckConstraint(condition=models.Q(amount__gt=0), name="expense_amount_gt_0"),
            # Téléphone du fournisseur obligatoire en mobile money ; motif obligatoire en espèces.
            models.CheckConstraint(
                condition=~models.Q(payout_method="MOBILE_MONEY") | ~models.Q(supplier_phone=""),
                name="expense_mobile_money_needs_phone",
            ),
            models.CheckConstraint(
                condition=~models.Q(payout_method="CASH_WITHDRAWAL") | ~models.Q(cash_reason=""),
                name="expense_cash_needs_reason",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.purpose} — {self.amount} FCFA"


class ExpenseApproval(UUIDModel):
    class Decision(models.TextChoices):
        APPROVE = "APPROVE", "Valider"
        REJECT = "REJECT", "Refuser"

    expense = models.ForeignKey(
        Expense, verbose_name="dépense", on_delete=models.PROTECT, related_name="approvals"
    )
    approver = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="validateur",
        on_delete=models.PROTECT,
        related_name="+",
    )
    decision = models.CharField("décision", max_length=8, choices=Decision.choices)
    comment = models.TextField("commentaire", blank=True)
    created_at = models.DateTimeField("le", default=timezone.now, editable=False)

    class Meta:
        verbose_name = "validation de dépense"
        verbose_name_plural = "validations de dépense"
        constraints = [
            models.UniqueConstraint(fields=["expense", "approver"], name="approval_unique_pair"),
            models.CheckConstraint(
                condition=~models.Q(decision="REJECT") | ~models.Q(comment=""),
                name="approval_reject_needs_comment",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.get_decision_display()} — {self.approver}"
