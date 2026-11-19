"""B4.12 — saisons, scores des quartiers, points et badges.

Les valeurs du score ne sont pas des montants : elles utilisent des décimaux (B9).
L'attribution automatique des badges est en V2 ; seules leurs définitions existent.
"""

from decimal import Decimal

from django.conf import settings
from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType
from django.db import models
from django.utils import timezone

from apps.core.models import UUIDModel


class Season(UUIDModel):
    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "En cours"
        CLOSED = "CLOSED", "Close"

    name = models.CharField("nom", max_length=60)
    starts_at = models.DateTimeField("début")
    ends_at = models.DateTimeField("fin")
    status = models.CharField("statut", max_length=6, choices=Status.choices, default=Status.ACTIVE)
    closed_at = models.DateTimeField("close le", null=True, blank=True)

    class Meta:
        verbose_name = "saison"
        verbose_name_plural = "saisons"
        ordering = ["-starts_at"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(ends_at__gt=models.F("starts_at")),
                name="season_ends_after_start",
            ),
            models.UniqueConstraint(
                fields=["status"], condition=models.Q(status="ACTIVE"), name="season_one_active"
            ),
        ]

    def __str__(self) -> str:
        return self.name


def _score(name: str, digits: int = 5, places: int = 2) -> "models.DecimalField[Decimal, Decimal]":
    return models.DecimalField(name, max_digits=digits, decimal_places=places, default=Decimal("0"))


class QuartierScore(UUIDModel):
    season = models.ForeignKey(
        Season, verbose_name="saison", on_delete=models.PROTECT, related_name="scores"
    )
    quartier = models.ForeignKey(
        "geo.Quartier", verbose_name="quartier", on_delete=models.PROTECT, related_name="scores"
    )
    eligible = models.BooleanField("classé", default=False)
    activity_raw = _score("activité (brut)", 12, 4)
    participation_raw = _score("participation (brut)", 12, 4)
    cleanliness_raw = _score("propreté (brut)", 12, 4)
    resolution_raw = _score("résolution (brut)", 12, 4)
    mobilization_raw = _score("mobilisation (brut)", 12, 4)
    activity = _score("activité")
    participation = _score("participation")
    cleanliness = _score("propreté")
    resolution = _score("résolution")
    mobilization = _score("mobilisation")
    total = _score("score", 6)
    progression = models.DecimalField(
        "progression", max_digits=7, decimal_places=2, null=True, blank=True
    )
    rank_national = models.PositiveIntegerField("rang national", null=True, blank=True)
    rank_commune = models.PositiveIntegerField("rang dans la commune", null=True, blank=True)
    rank_progression = models.PositiveIntegerField("rang de progression", null=True, blank=True)
    is_final = models.BooleanField("définitif", default=False)
    computed_at = models.DateTimeField("calculé le", default=timezone.now)

    class Meta:
        verbose_name = "score de quartier"
        verbose_name_plural = "scores des quartiers"
        constraints = [
            models.UniqueConstraint(fields=["season", "quartier"], name="score_once_per_season"),
            models.CheckConstraint(
                condition=models.Q(total__gte=0, total__lte=1000), name="score_total_0_to_1000"
            ),
            *[
                models.CheckConstraint(
                    condition=models.Q(**{f"{field}__gte": 0, f"{field}__lte": 100}),
                    name=f"score_{field}_0_to_100",
                )
                for field in (
                    "activity",
                    "participation",
                    "cleanliness",
                    "resolution",
                    "mobilization",
                )
            ],
        ]

    def __str__(self) -> str:
        return f"{self.quartier} — {self.season}"


class PointEvent(models.Model):
    """Gain ou retrait de points (A8.9) ; les retraits restent visibles dans l'historique."""

    class Reason(models.TextChoices):
        EVENT_REGISTRATION = "EVENT_REGISTRATION", "Inscription à une séance"
        EVENT_NO_SHOW = "EVENT_NO_SHOW", "Inscription sans présence"
        EVENT_ATTENDANCE = "EVENT_ATTENDANCE", "Présence validée à une séance"
        REPORT_CONFIRMED = "REPORT_CONFIRMED", "Signalement confirmé"
        REPORT_RESOLVED = "REPORT_RESOLVED", "Signalement résolu"
        REPORT_CONFIRMATION = "REPORT_CONFIRMATION", "Confirmation d'un signalement"
        DONATION = "DONATION", "Don"
        EVENT_REVIEW = "EVENT_REVIEW", "Revue de séance"
        VOUCH = "VOUCH", "Parrainage d'un membre vérifié"
        VOTE = "VOTE", "Vote"
        CONTENT_REJECTED = "CONTENT_REJECTED", "Contenu rejeté"

    id = models.BigAutoField(primary_key=True)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="utilisateur",
        on_delete=models.PROTECT,
        related_name="point_events",
    )
    points = models.IntegerField("points")
    reason = models.CharField("motif", max_length=20, choices=Reason.choices)
    target_type = models.ForeignKey(
        ContentType,
        verbose_name="type de cible",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="+",
    )
    target_id = models.UUIDField("identifiant de la cible", null=True, blank=True)
    target = GenericForeignKey("target_type", "target_id")
    created_at = models.DateTimeField("le", default=timezone.now, editable=False)

    class Meta:
        verbose_name = "points gagnés ou retirés"
        verbose_name_plural = "historique des points"
        constraints = [
            models.CheckConstraint(condition=~models.Q(points=0), name="point_event_not_0")
        ]

    def __str__(self) -> str:
        return f"{self.user} : {self.points:+d} ({self.get_reason_display()})"


class Badge(UUIDModel):
    code = models.SlugField("code", max_length=40, unique=True)
    name = models.CharField("nom", max_length=80)
    description = models.TextField("description")
    icon = models.CharField("icône", max_length=60)
    for_quartier = models.BooleanField("badge de quartier", default=False)
    rule = models.TextField("condition d'attribution")

    class Meta:
        verbose_name = "badge"
        verbose_name_plural = "badges"

    def __str__(self) -> str:
        return self.name


class UserBadge(UUIDModel):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="utilisateur",
        on_delete=models.CASCADE,
        related_name="badges",
    )
    badge = models.ForeignKey(Badge, verbose_name="badge", on_delete=models.PROTECT)
    awarded_at = models.DateTimeField("obtenu le", default=timezone.now)

    class Meta:
        verbose_name = "badge obtenu"
        verbose_name_plural = "badges obtenus"
        constraints = [models.UniqueConstraint(fields=["user", "badge"], name="user_badge_once")]

    def __str__(self) -> str:
        return f"{self.user} — {self.badge}"


class QuartierBadge(UUIDModel):
    quartier = models.ForeignKey(
        "geo.Quartier", verbose_name="quartier", on_delete=models.CASCADE, related_name="badges"
    )
    badge = models.ForeignKey(Badge, verbose_name="badge", on_delete=models.PROTECT)
    season = models.ForeignKey(Season, verbose_name="saison", on_delete=models.PROTECT)
    awarded_at = models.DateTimeField("obtenu le", default=timezone.now)

    class Meta:
        verbose_name = "badge de quartier"
        verbose_name_plural = "badges de quartier"
        constraints = [
            models.UniqueConstraint(
                fields=["quartier", "badge", "season"], name="quartier_badge_once_per_season"
            )
        ]

    def __str__(self) -> str:
        return f"{self.quartier} — {self.badge} ({self.season})"
