import secrets
from datetime import timedelta

from django.conf import settings
from django.contrib.gis.db import models as gis_models
from django.db import models
from django.utils import timezone

from apps.core.models import UUIDModel


def new_checkin_secret() -> str:
    """Secret du QR de présence (32 caractères) ; jamais renvoyé par l'API."""
    return secrets.token_hex(16)


class Event(UUIDModel):
    """B4.8 — séance (salubrité, plantation…). Durée de 30 min à 8 h (RG-SEA-01)."""

    class Type(models.TextChoices):
        SALUBRITE = "SALUBRITE", "Salubrité"
        PLANTATION = "PLANTATION", "Plantation"
        REPARATION = "REPARATION", "Réparation"
        SENSIBILISATION = "SENSIBILISATION", "Sensibilisation"
        AUTRE = "AUTRE", "Autre"

    class ModerationReason(models.TextChoices):
        """SEA-09 et SPEC-04 — pourquoi la séance attend la décision d'un modérateur."""

        NO_REVIEW = "NO_REVIEW", "Pas de revue sous 72 h"
        DIVERGENT = "DIVERGENT", "Revues contradictoires"
        LATE_PHOTOS = "LATE_PHOTOS", "Photos reçues en retard"

    class Status(models.TextChoices):
        PLANNED = "PLANNED", "Prévue"
        ONGOING = "ONGOING", "En cours"
        DONE = "DONE", "Terminée"
        VALIDATED = "VALIDATED", "Validée"
        REJECTED = "REJECTED", "Rejetée"
        CANCELLED = "CANCELLED", "Annulée"

    quartier = models.ForeignKey(
        "geo.Quartier", verbose_name="quartier", on_delete=models.PROTECT, related_name="events"
    )
    project = models.ForeignKey(
        "projects.Project",
        verbose_name="projet",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="events",
    )
    type = models.CharField("type", max_length=16, choices=Type.choices)
    title = models.CharField("titre", max_length=140)
    description = models.TextField("description", blank=True)
    address = models.CharField("adresse", max_length=255, blank=True)
    location = gis_models.PointField("lieu", geography=True)
    starts_at = models.DateTimeField("début")
    ends_at = models.DateTimeField("fin")
    max_participants = models.PositiveIntegerField("places", null=True, blank=True)
    equipment = models.TextField("matériel prévu", blank=True)
    status = models.CharField(
        "statut", max_length=10, choices=Status.choices, default=Status.PLANNED
    )
    checkin_secret = models.CharField(
        "secret du QR", max_length=32, default=new_checkin_secret, editable=False
    )
    counts_for_ranking = models.BooleanField("compte pour le classement", default=False)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="créée par",
        on_delete=models.PROTECT,
        related_name="events_created",
    )
    closed_at = models.DateTimeField("clôturée le", null=True, blank=True)
    validated_at = models.DateTimeField("validée le", null=True, blank=True)
    moderation_reason = models.CharField(
        "à modérer", max_length=12, choices=ModerationReason.choices, blank=True, db_index=True
    )
    moderation_requested_at = models.DateTimeField("modération demandée le", null=True, blank=True)
    # B8 — une photo géolocalisée à plus de 500 m du lieu : signalée, sans rejet automatique.
    photo_flagged = models.BooleanField("photo loin du lieu", default=False)
    reminded_day_before_at = models.DateTimeField("rappel de la veille", null=True, blank=True)
    reminded_hour_before_at = models.DateTimeField("rappel 1 h avant", null=True, blank=True)
    created_at = models.DateTimeField("créée le", default=timezone.now, editable=False)
    updated_at = models.DateTimeField("modifiée le", auto_now=True)

    class Meta:
        verbose_name = "séance"
        verbose_name_plural = "séances"
        indexes = [
            models.Index(fields=["quartier", "-starts_at"], name="event_quartier_start_idx"),
            models.Index(fields=["status", "starts_at"], name="event_status_start_idx"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(ends_at__gte=models.F("starts_at") + timedelta(minutes=30))
                & models.Q(ends_at__lte=models.F("starts_at") + timedelta(hours=8)),
                name="event_duration_30min_to_8h",
            )
        ]

    def __str__(self) -> str:
        return self.title


class EventParticipant(UUIDModel):
    event = models.ForeignKey(
        Event, verbose_name="séance", on_delete=models.CASCADE, related_name="participants"
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="participant",
        on_delete=models.PROTECT,
        related_name="event_participations",
    )
    registered_at = models.DateTimeField("inscrit le", default=timezone.now)
    checked_in_at = models.DateTimeField("présence le", null=True, blank=True)
    checkin_location = gis_models.PointField(
        "position au pointage", geography=True, null=True, blank=True
    )
    checkin_offline = models.BooleanField("pointé hors ligne", default=False)
    device_time = models.DateTimeField("heure de l'appareil", null=True, blank=True)
    counts_for_score = models.BooleanField("compte pour le score", default=True)

    class Meta:
        verbose_name = "participant"
        verbose_name_plural = "participants"
        constraints = [
            models.UniqueConstraint(fields=["event", "user"], name="participant_once_per_event")
        ]

    def __str__(self) -> str:
        return f"{self.user} — {self.event}"


class EventReview(UUIDModel):
    """Revue d'une séance par un évaluateur (validité et note de propreté de 1 à 5)."""

    event = models.ForeignKey(
        Event, verbose_name="séance", on_delete=models.PROTECT, related_name="reviews"
    )
    reviewer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="évaluateur",
        on_delete=models.PROTECT,
        related_name="event_reviews",
    )
    claimed_at = models.DateTimeField("réservée le", default=timezone.now)
    submitted_at = models.DateTimeField("rendue le", null=True, blank=True)
    is_valid = models.BooleanField("séance valide", null=True, blank=True)
    cleanliness_score = models.PositiveSmallIntegerField("note de propreté", null=True, blank=True)
    comment = models.TextField("commentaire", blank=True)

    class Meta:
        verbose_name = "revue de séance"
        verbose_name_plural = "revues de séance"
        constraints = [
            models.UniqueConstraint(fields=["event", "reviewer"], name="review_once_per_event"),
            models.CheckConstraint(
                condition=models.Q(cleanliness_score__isnull=True)
                | models.Q(cleanliness_score__gte=1, cleanliness_score__lte=5),
                name="review_score_1_to_5",
            ),
        ]

    def __str__(self) -> str:
        return f"Revue de {self.event} par {self.reviewer}"
