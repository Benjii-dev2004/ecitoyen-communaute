from django.conf import settings
from django.db import models
from django.utils import timezone

from apps.core.models import UUIDModel


class Membership(UUIDModel):
    """B4.3 — quartier de résidence, un seul par utilisateur ; historique dans l'audit."""

    class Role(models.TextChoices):
        MEMBER = "MEMBER", "Membre"
        ANIMATOR = "ANIMATOR", "Animateur"
        TREASURER = "TREASURER", "Trésorier"

    class Verification(models.TextChoices):
        NONE = "NONE", "Non vérifié"
        GPS = "GPS", "Position GPS"
        VOUCHES = "VOUCHES", "Parrainages"
        MODERATOR = "MODERATOR", "Modérateur"

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        verbose_name="utilisateur",
        on_delete=models.PROTECT,
        related_name="membership",
    )
    quartier = models.ForeignKey(
        "geo.Quartier", verbose_name="quartier", on_delete=models.PROTECT, related_name="members"
    )
    role = models.CharField("rôle", max_length=10, choices=Role.choices, default=Role.MEMBER)
    role_until = models.DateField("fin du mandat", null=True, blank=True)
    verified_by = models.CharField(
        "vérification", max_length=10, choices=Verification.choices, default=Verification.NONE
    )
    verified_at = models.DateTimeField("vérifié le", null=True, blank=True)
    joined_at = models.DateTimeField("adhésion le", default=timezone.now)
    changed_at = models.DateTimeField("dernier changement de quartier", null=True, blank=True)

    class Meta:
        verbose_name = "adhésion"
        verbose_name_plural = "adhésions"

    def __str__(self) -> str:
        return f"{self.user} — {self.quartier}"


class Vouch(UUIDModel):
    """Parrainage de résidence : deux parrainages de membres vérifiés valent vérification."""

    voucher = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="parrain",
        on_delete=models.PROTECT,
        related_name="vouches_given",
    )
    vouchee = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="parrainé",
        on_delete=models.PROTECT,
        related_name="vouches_received",
    )
    quartier = models.ForeignKey("geo.Quartier", verbose_name="quartier", on_delete=models.PROTECT)
    created_at = models.DateTimeField("créé le", default=timezone.now, editable=False)

    class Meta:
        verbose_name = "parrainage"
        verbose_name_plural = "parrainages"
        constraints = [
            models.UniqueConstraint(fields=["voucher", "vouchee"], name="vouch_unique_pair"),
            models.CheckConstraint(
                condition=~models.Q(voucher=models.F("vouchee")), name="vouch_not_self"
            ),
        ]

    def __str__(self) -> str:
        return f"{self.voucher} → {self.vouchee}"


class Follow(UUIDModel):
    """Abonnement à un quartier (diaspora, voisins)."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="utilisateur",
        on_delete=models.CASCADE,
        related_name="follows",
    )
    quartier = models.ForeignKey(
        "geo.Quartier", verbose_name="quartier", on_delete=models.CASCADE, related_name="followers"
    )
    created_at = models.DateTimeField("créé le", default=timezone.now, editable=False)

    class Meta:
        verbose_name = "abonnement"
        verbose_name_plural = "abonnements"
        constraints = [
            models.UniqueConstraint(fields=["user", "quartier"], name="follow_unique_pair")
        ]

    def __str__(self) -> str:
        return f"{self.user} suit {self.quartier}"
