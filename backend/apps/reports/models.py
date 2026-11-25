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

    class RejectionKind(models.TextChoices):
        """RG-SIG-02 et RG-SIG-06 — seul le rejet pour abus compte pour le blocage."""

        ABUSE = "ABUSE", "Abus"
        PERSON_VISIBLE = "PERSON_VISIBLE", "Personne ou plaque visible"
        NOT_RELEVANT = "NOT_RELEVANT", "Hors sujet ou inexact"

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
    rejection_kind = models.CharField(
        "type de rejet", max_length=16, choices=RejectionKind.choices, blank=True
    )
    rejected_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="rejeté par",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="+",
    )
    rejected_at = models.DateTimeField("rejeté le", null=True, blank=True)
    # Visible du public seulement quand sa photo est vérifiée et prête (SIG-01, B16).
    published_at = models.DateTimeField("publié le", null=True, blank=True)
    photo_flagged = models.BooleanField("photo loin du lieu", default=False)
    # Clé choisie par le téléphone : un envoi rejoué hors ligne ne crée pas de doublon (B14).
    client_key = models.UUIDField("clé d'envoi", null=True, blank=True, editable=False)
    created_at = models.DateTimeField("créé le", default=timezone.now, editable=False)
    updated_at = models.DateTimeField("modifié le", auto_now=True)

    class Meta:
        verbose_name = "signalement"
        verbose_name_plural = "signalements"
        constraints = [
            models.UniqueConstraint(
                fields=["author", "client_key"],
                condition=models.Q(client_key__isnull=False),
                name="report_client_key_once",
            )
        ]
        indexes = [
            models.Index(fields=["quartier", "status"], name="report_quartier_status"),
            models.Index(fields=["author", "created_at"], name="report_author_created"),
            models.Index(fields=["author", "rejection_kind"], name="report_author_rejection"),
            models.Index(fields=["published_at"], name="report_published"),
        ]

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
