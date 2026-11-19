"""B4.11 — votes. Pour garantir le secret, la participation et le choix sont stockés séparément,
sans aucun lien entre eux : le bulletin (`PollVote`) ne porte ni personne, ni heure, et son
identifiant est aléatoire pour qu'aucun ordre d'enregistrement ne permette de le rapprocher.
"""

from django.conf import settings
from django.db import models
from django.utils import timezone

from apps.core.models import UUIDModel


class Poll(UUIDModel):
    class Kind(models.TextChoices):
        EXPENSE = "EXPENSE", "Dépense"
        PROJECT = "PROJECT", "Projet"
        ELECTION = "ELECTION", "Élection"
        SURVEY = "SURVEY", "Consultation"

    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Brouillon"
        OPEN = "OPEN", "Ouvert"
        CLOSED = "CLOSED", "Clos"

    class Result(models.TextChoices):
        APPROVED = "APPROVED", "Approuvé"
        REJECTED = "REJECTED", "Rejeté"
        NO_QUORUM = "NO_QUORUM", "Quorum non atteint"

    quartier = models.ForeignKey(
        "geo.Quartier", verbose_name="quartier", on_delete=models.PROTECT, related_name="polls"
    )
    kind = models.CharField("type", max_length=10, choices=Kind.choices)
    question = models.CharField("question", max_length=255)
    expense = models.ForeignKey(
        "expenses.Expense",
        verbose_name="dépense",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="polls",
    )
    project = models.ForeignKey(
        "projects.Project",
        verbose_name="projet",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="polls",
    )
    status = models.CharField("statut", max_length=8, choices=Status.choices, default=Status.DRAFT)
    opens_at = models.DateTimeField("ouverture", null=True, blank=True)
    closes_at = models.DateTimeField("clôture", null=True, blank=True)
    eligible_count = models.PositiveIntegerField("membres vérifiés à l'ouverture", default=0)
    quorum_required = models.PositiveIntegerField("quorum requis", default=0)
    result = models.CharField("résultat", max_length=10, choices=Result.choices, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="créé par",
        on_delete=models.PROTECT,
        related_name="+",
    )
    created_at = models.DateTimeField("créé le", default=timezone.now, editable=False)

    class Meta:
        verbose_name = "vote"
        verbose_name_plural = "votes"

    def __str__(self) -> str:
        return self.question


class PollOption(UUIDModel):
    poll = models.ForeignKey(
        Poll, verbose_name="vote", on_delete=models.CASCADE, related_name="options"
    )
    label = models.CharField("libellé", max_length=140)
    candidate = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="candidat",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="+",
    )

    class Meta:
        verbose_name = "choix"
        verbose_name_plural = "choix"

    def __str__(self) -> str:
        return self.label


class PollParticipation(UUIDModel):
    """Qui a voté, sans le choix : empêche de voter deux fois. Date sans heure."""

    poll = models.ForeignKey(
        Poll, verbose_name="vote", on_delete=models.PROTECT, related_name="participations"
    )
    voter = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name="votant", on_delete=models.PROTECT, related_name="+"
    )
    voted_on = models.DateField("a voté le")

    class Meta:
        verbose_name = "participation"
        verbose_name_plural = "participations"
        constraints = [
            models.UniqueConstraint(fields=["poll", "voter"], name="participation_once_per_poll")
        ]

    def __str__(self) -> str:
        return f"{self.voter} — {self.poll}"


class PollVote(UUIDModel):
    """Bulletin anonyme : aucune référence à la personne, aucun horodatage."""

    poll = models.ForeignKey(
        Poll, verbose_name="vote", on_delete=models.PROTECT, related_name="ballots"
    )
    option = models.ForeignKey(
        PollOption, verbose_name="choix", on_delete=models.PROTECT, related_name="ballots"
    )

    class Meta:
        verbose_name = "bulletin"
        verbose_name_plural = "bulletins"

    def __str__(self) -> str:
        return f"Bulletin — {self.option}"
