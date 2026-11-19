from django.contrib.gis.db import models as gis_models
from django.db import models
from django.utils import timezone

from apps.core.models import UUIDModel


class Region(UUIDModel):
    name = models.CharField("nom", max_length=80, unique=True)
    code = models.CharField("code", max_length=10, blank=True)

    class Meta:
        verbose_name = "région"
        verbose_name_plural = "régions"
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name


class Commune(UUIDModel):
    region = models.ForeignKey(
        Region, verbose_name="région", on_delete=models.PROTECT, related_name="communes"
    )
    name = models.CharField("nom", max_length=80)

    class Meta:
        verbose_name = "commune"
        verbose_name_plural = "communes"
        ordering = ["region__name", "name"]
        constraints = [
            models.UniqueConstraint(fields=["region", "name"], name="commune_unique_in_region")
        ]

    def __str__(self) -> str:
        return self.name


class Quartier(UUIDModel):
    """B4.2 — quartier ; positions en WGS84, type géographie de PostGIS (distances en mètres)."""

    class State(models.TextChoices):
        CONSTITUTION = "CONSTITUTION", "En constitution"
        OPEN = "OPEN", "Ouvert"

    commune = models.ForeignKey(
        Commune, verbose_name="commune", on_delete=models.PROTECT, related_name="quartiers"
    )
    name = models.CharField("nom", max_length=120)
    slug = models.SlugField("adresse courte", max_length=140, unique=True)
    description = models.TextField("description", blank=True)
    center = gis_models.PointField("centre", geography=True, null=True, blank=True)
    boundary = gis_models.MultiPolygonField("limites", geography=True, null=True, blank=True)
    population_estimate = models.PositiveIntegerField("population estimée", null=True, blank=True)
    cover = models.ForeignKey(
        "uploads.Media",
        verbose_name="couverture",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    state = models.CharField(
        "état", max_length=12, choices=State.choices, default=State.CONSTITUTION
    )
    is_frozen = models.BooleanField("gelé", default=False)
    frozen_reason = models.TextField("motif du gel", blank=True)
    frozen_at = models.DateTimeField("gelé le", null=True, blank=True)
    is_active = models.BooleanField("visible", default=True)
    created_at = models.DateTimeField("créé le", default=timezone.now, editable=False)
    updated_at = models.DateTimeField("modifié le", auto_now=True)

    class Meta:
        verbose_name = "quartier"
        verbose_name_plural = "quartiers"
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(fields=["commune", "name"], name="quartier_unique_in_commune")
        ]

    def __str__(self) -> str:
        return self.name
