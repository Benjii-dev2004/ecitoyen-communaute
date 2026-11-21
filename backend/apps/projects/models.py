from django.conf import settings
from django.db import models
from django.utils import timezone

from apps.core.models import UUIDModel


class Project(UUIDModel):
    """B4.6 — projet du quartier ; l'objectif égale la somme des lignes de budget."""

    class Category(models.TextChoices):
        SALUBRITE = "SALUBRITE", "Salubrité"
        EQUIPEMENT = "EQUIPEMENT", "Équipement"
        ECLAIRAGE = "ECLAIRAGE", "Éclairage"
        EAU = "EAU", "Eau"
        VOIRIE = "VOIRIE", "Voirie"
        ESPACE_VERT = "ESPACE_VERT", "Espace vert"
        EDUCATION = "EDUCATION", "Éducation"
        AUTRE = "AUTRE", "Autre"

    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Brouillon"
        VOTING = "VOTING", "En vote"
        FUNDRAISING = "FUNDRAISING", "En collecte"
        IN_PROGRESS = "IN_PROGRESS", "En cours"
        COMPLETED = "COMPLETED", "Terminé"
        CANCELLED = "CANCELLED", "Annulé"

    quartier = models.ForeignKey(
        "geo.Quartier", verbose_name="quartier", on_delete=models.PROTECT, related_name="projects"
    )
    title = models.CharField("titre", max_length=140)
    slug = models.SlugField("adresse courte", max_length=160, unique=True)
    description = models.TextField("description", blank=True)
    category = models.CharField("catégorie", max_length=12, choices=Category.choices)
    goal_amount = models.BigIntegerField("objectif (FCFA)")
    status = models.CharField("statut", max_length=12, choices=Status.choices, default=Status.DRAFT)
    start_date = models.DateField("début", null=True, blank=True)
    end_date = models.DateField("fin", null=True, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="créé par",
        on_delete=models.PROTECT,
        related_name="projects_created",
    )
    cover = models.ForeignKey(
        "uploads.Media",
        verbose_name="couverture",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    cancelled_reason = models.TextField("motif d'annulation", blank=True)
    # RG-PRJ-06 : l'animateur demande l'annulation, un trésorier la confirme.
    cancel_requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="annulation demandée par",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="+",
    )
    cancel_requested_at = models.DateTimeField("annulation demandée le", null=True, blank=True)
    # Clé d'unicité de la clôture ou de l'annulation, qui rend le reliquat au coffre (B10).
    closing_key = models.UUIDField("clé de clôture", null=True, blank=True, unique=True)
    completed_at = models.DateTimeField("terminé le", null=True, blank=True)
    created_at = models.DateTimeField("créé le", default=timezone.now, editable=False)
    updated_at = models.DateTimeField("modifié le", auto_now=True)

    class Meta:
        verbose_name = "projet"
        verbose_name_plural = "projets"
        constraints = [
            models.CheckConstraint(condition=models.Q(goal_amount__gt=0), name="project_goal_gt_0")
        ]

    def __str__(self) -> str:
        return self.title


class BudgetItem(UUIDModel):
    project = models.ForeignKey(
        Project, verbose_name="projet", on_delete=models.CASCADE, related_name="budget_items"
    )
    position = models.PositiveSmallIntegerField("ordre", default=0)
    label = models.CharField("libellé", max_length=140)
    quantity = models.PositiveIntegerField("quantité")
    unit_price = models.BigIntegerField("prix unitaire (FCFA)")

    class Meta:
        verbose_name = "ligne de budget"
        verbose_name_plural = "lignes de budget"
        constraints = [
            models.CheckConstraint(condition=models.Q(quantity__gt=0), name="budget_quantity_gt_0"),
            models.CheckConstraint(
                condition=models.Q(unit_price__gte=0), name="budget_unit_price_gte_0"
            ),
        ]

    @property
    def total(self) -> int:
        return self.quantity * self.unit_price

    def __str__(self) -> str:
        return self.label


class AllocationRequest(UUIDModel):
    """Allocation du coffre du quartier vers un projet."""

    class Status(models.TextChoices):
        PENDING = "PENDING", "En attente"
        APPROVED = "APPROVED", "Approuvée"
        REJECTED = "REJECTED", "Refusée"

    project = models.ForeignKey(
        Project, verbose_name="projet", on_delete=models.PROTECT, related_name="allocations"
    )
    amount = models.BigIntegerField("montant (FCFA)")
    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="demandée par",
        on_delete=models.PROTECT,
        related_name="+",
    )
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="décidée par",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="+",
    )
    status = models.CharField(
        "statut", max_length=10, choices=Status.choices, default=Status.PENDING
    )
    created_at = models.DateTimeField("demandée le", default=timezone.now, editable=False)
    decided_at = models.DateTimeField("décidée le", null=True, blank=True)
    # Clé d'unicité de la décision, qui crée le mouvement coffre → projet (B10).
    decision_key = models.UUIDField("clé de décision", null=True, blank=True, unique=True)

    class Meta:
        verbose_name = "allocation"
        verbose_name_plural = "allocations"
        constraints = [
            models.CheckConstraint(condition=models.Q(amount__gt=0), name="allocation_amount_gt_0")
        ]

    def __str__(self) -> str:
        return f"{self.project} — {self.amount} FCFA"
