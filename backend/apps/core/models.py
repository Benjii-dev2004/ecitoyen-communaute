"""Bases communes du modèle de données (B4).

Conventions : identifiant UUID pour les entités, montants en FCFA entiers (`BigIntegerField`,
jamais de nombre à virgule), dates en UTC. Les dates de création utilisent `default=timezone.now`
plutôt que `auto_now_add` pour rester explicites et reproductibles (données de démonstration).
"""

import uuid

from django.db import models


class UUIDModel(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    class Meta:
        abstract = True


class Locale(models.TextChoices):
    FR = "fr", "Français"
    HA = "ha", "Hausa"
    DJE = "dje", "Zarma"


class MobileMoneyMethod(models.TextChoices):
    """Moyens de paiement (B4.5), partagés par les dons et les paiements sortants."""

    AIRTEL_MONEY = "AIRTEL_MONEY", "Airtel Money"
    MOOV_MONEY = "MOOV_MONEY", "Moov Money"
    ZAMANI_CASH = "ZAMANI_CASH", "Zamani Cash"
    CARD = "CARD", "Carte bancaire"
    CASH = "CASH", "Espèces"
