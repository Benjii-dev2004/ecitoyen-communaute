from django.conf import settings
from django.contrib.gis.db import models as gis_models
from django.db import models
from django.utils import timezone

from apps.core.models import UUIDModel


class Report(UUIDModel):
    """B4.9 — signalement citoyen ; le quartier est déduit de la position."""

    class Category(models.TextChoices):
        DECHETS = "DECHETS", "Déchets"
        CANIVEAU = "CANIVEAU", "Caniveau"
        ECLAIRAGE = "ECLAIRAGE", "Éclairage"
        EAU = "EAU", "Eau"
        VOIRIE = "VOIRIE", "Voirie"
        AUTRE = "AUTRE", "Autre"

    class Status(models.TextChoices):
        OPEN = "OPEN", "Ouvert"
        CONFIRMED = "CONFIRMED", "Confirmé"
        IN_PROGRESS = "IN_PROGRESS", "En cours"
        RESOLVED = "RESOLVED", "Résolu"
        REJECTED = "REJECTED", "Rejeté"
        DUPLICATE = "DUPLICATE", "Doublon"

    quartier = models.ForeignKey(
        "geo.Quartier", verbose_name="quartier", on_delete=models.PROTECT, related_name="reports"
    )
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="auteur",
        on_delete=models.PROTECT,
        related_name="reports",
    )
    category = models.CharField("catégorie", max_length=10, choices=Category.choices)
    description = models.CharField("description", max_length=280)
    location = gis_models.PointField("position", geography=True)
    status = models.CharField("statut", max_length=12, choices=Status.choices, default=Status.OPEN)
    confirmations_count = models.PositiveIntegerField("confirmations", default=0)
    duplicate_of = models.ForeignKey(
        "self",
        verbose_name="doublon de",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="duplicates",
    )
    resolved_by_event = models.ForeignKey(
        "events.Event",
        verbose_name="résolu par la séance",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="resolved_reports",
    )
    resolved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="résolu par",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="+",
    )
    resolved_at = models.DateTimeField("résolu le", null=True, blank=True)
    rejected_reason = models.TextField("motif du rejet", blank=True)
    created_at = models.DateTimeField("créé le", default=timezone.now, editable=False)
    updated_at = models.DateTimeField("modifié le", auto_now=True)

    class Meta:
        verbose_name = "signalement"
        verbose_name_plural = "signalements"

    def __str__(self) -> str:
        return f"{self.get_category_display()} — {self.quartier}"


class ReportConfirmation(UUIDModel):
    report = models.ForeignKey(
        Report, verbose_name="signalement", on_delete=models.CASCADE, related_name="confirmations"
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="utilisateur",
        on_delete=models.PROTECT,
        related_name="+",
    )
    created_at = models.DateTimeField("le", default=timezone.now, editable=False)

    class Meta:
        verbose_name = "confirmation"
        verbose_name_plural = "confirmations"
        constraints = [
            models.UniqueConstraint(fields=["report", "user"], name="confirmation_once_per_report")
        ]

    def __str__(self) -> str:
        return f"{self.user} confirme {self.report}"
