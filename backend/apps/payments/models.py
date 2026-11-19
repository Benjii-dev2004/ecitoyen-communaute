"""B4.5 — dons et paiements, en FCFA entiers. Partenaires et doublements : V2, non créés."""

import secrets

from django.conf import settings
from django.db import models
from django.utils import timezone

from apps.core.models import MobileMoneyMethod, UUIDModel
from apps.users.models import phone_validator

# Alphabet sans caractères ambigus (0/O, 1/I/L) pour une référence lisible au téléphone.
SHORT_REF_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"


def new_short_ref() -> str:
    return "".join(secrets.choice(SHORT_REF_ALPHABET) for _ in range(8))


class Donation(UUIDModel):
    class Status(models.TextChoices):
        PENDING = "PENDING", "En attente"
        SUCCEEDED = "SUCCEEDED", "Réussi"
        FAILED = "FAILED", "Échoué"
        EXPIRED = "EXPIRED", "Expiré"
        REFUNDED = "REFUNDED", "Remboursé"
        CANCELLED = "CANCELLED", "Annulé"

    short_ref = models.CharField(
        "référence", max_length=8, unique=True, default=new_short_ref, editable=False
    )
    donor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="donateur",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="donations",
    )
    donor_name = models.CharField("nom du donateur", max_length=120, blank=True)
    # Pour le reçu uniquement ; jamais exposé publiquement.
    donor_phone = models.CharField(
        "téléphone du donateur", max_length=16, blank=True, validators=[phone_validator]
    )
    is_anonymous = models.BooleanField("anonyme", default=False)
    quartier = models.ForeignKey(
        "geo.Quartier", verbose_name="quartier", on_delete=models.PROTECT, related_name="donations"
    )
    project = models.ForeignKey(
        "projects.Project",
        verbose_name="projet",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="donations",
    )
    amount = models.BigIntegerField("montant pour le quartier (FCFA)")
    fee_amount = models.BigIntegerField("frais (FCFA)", default=0)
    cover_fees = models.BooleanField("frais couverts par le donateur", default=False)
    platform_tip = models.BigIntegerField("contribution à la plateforme (FCFA)", default=0)
    total_charged = models.BigIntegerField("total débité (FCFA)")
    method = models.CharField("moyen de paiement", max_length=12, choices=MobileMoneyMethod.choices)
    provider = models.CharField("agrégateur", max_length=30)
    provider_ref = models.CharField(
        "référence de l'agrégateur", max_length=100, unique=True, null=True, blank=True
    )
    idempotency_key = models.UUIDField("clé d'unicité", unique=True)
    status = models.CharField(
        "statut", max_length=10, choices=Status.choices, default=Status.PENDING
    )
    created_at = models.DateTimeField("créé le", default=timezone.now, editable=False)
    confirmed_at = models.DateTimeField("confirmé le", null=True, blank=True)

    class Meta:
        verbose_name = "don"
        verbose_name_plural = "dons"
        constraints = [
            models.CheckConstraint(condition=models.Q(amount__gt=0), name="donation_amount_gt_0"),
            models.CheckConstraint(
                condition=models.Q(fee_amount__gte=0), name="donation_fee_gte_0"
            ),
            models.CheckConstraint(
                condition=models.Q(platform_tip__gte=0), name="donation_tip_gte_0"
            ),
            models.CheckConstraint(
                condition=models.Q(total_charged__gt=0), name="donation_total_gt_0"
            ),
        ]

    def __str__(self) -> str:
        return f"Don {self.short_ref} — {self.amount} FCFA"


class Payout(UUIDModel):
    """Paiement sortant vers un fournisseur, pour une dépense validée."""

    class Status(models.TextChoices):
        PENDING = "PENDING", "En attente"
        SUCCEEDED = "SUCCEEDED", "Réussi"
        FAILED = "FAILED", "Échoué"

    expense = models.ForeignKey(
        "expenses.Expense", verbose_name="dépense", on_delete=models.PROTECT, related_name="payouts"
    )
    amount = models.BigIntegerField("montant (FCFA)")
    method = models.CharField("moyen de paiement", max_length=12, choices=MobileMoneyMethod.choices)
    phone = models.CharField("téléphone", max_length=16, validators=[phone_validator])
    provider = models.CharField("agrégateur", max_length=30)
    provider_ref = models.CharField(
        "référence de l'agrégateur", max_length=100, unique=True, null=True, blank=True
    )
    status = models.CharField(
        "statut", max_length=10, choices=Status.choices, default=Status.PENDING
    )
    attempts = models.PositiveSmallIntegerField("tentatives", default=0)
    last_error = models.TextField("dernière erreur", blank=True)
    created_at = models.DateTimeField("créé le", default=timezone.now, editable=False)
    completed_at = models.DateTimeField("terminé le", null=True, blank=True)

    class Meta:
        verbose_name = "paiement sortant"
        verbose_name_plural = "paiements sortants"
        constraints = [
            models.CheckConstraint(condition=models.Q(amount__gt=0), name="payout_amount_gt_0")
        ]

    def __str__(self) -> str:
        return f"Paiement {self.amount} FCFA — {self.get_status_display()}"


class WebhookEvent(UUIDModel):
    """Notification reçue d'un agrégateur. Elle ne crédite jamais un don à elle seule (B23)."""

    provider = models.CharField("agrégateur", max_length=30)
    external_id = models.CharField("identifiant externe", max_length=100)
    payload = models.JSONField("contenu")
    signature_ok = models.BooleanField("signature valide", default=False)
    processed_at = models.DateTimeField("traitée le", null=True, blank=True)
    error = models.TextField("erreur", blank=True)
    created_at = models.DateTimeField("reçue le", default=timezone.now, editable=False)

    class Meta:
        verbose_name = "notification de paiement"
        verbose_name_plural = "notifications de paiement"
        constraints = [
            models.UniqueConstraint(
                fields=["provider", "external_id"], name="webhook_unique_per_provider"
            )
        ]

    def __str__(self) -> str:
        return f"{self.provider} — {self.external_id}"


class ReconciliationReport(UUIDModel):
    """Réconciliation quotidienne registre / relevé de l'agrégateur."""

    class Status(models.TextChoices):
        OK = "OK", "Concordant"
        MISMATCH = "MISMATCH", "Écart"

    date = models.DateField("date")
    provider = models.CharField("agrégateur", max_length=30)
    ledger_total = models.BigIntegerField("total du registre (FCFA)")
    provider_total = models.BigIntegerField("total de l'agrégateur (FCFA)")
    difference = models.BigIntegerField("écart (FCFA)")
    details = models.JSONField("détail", default=dict, blank=True)
    status = models.CharField("résultat", max_length=8, choices=Status.choices)
    created_at = models.DateTimeField("créé le", default=timezone.now, editable=False)

    class Meta:
        verbose_name = "réconciliation"
        verbose_name_plural = "réconciliations"
        constraints = [
            # Tâche idempotente (B11) : un seul rapport par jour et par agrégateur.
            models.UniqueConstraint(fields=["date", "provider"], name="reconciliation_unique_day")
        ]

    def __str__(self) -> str:
        return f"{self.date:%d/%m/%Y} — {self.provider} — {self.get_status_display()}"
