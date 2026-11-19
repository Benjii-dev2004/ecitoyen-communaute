from django.db import models
from django.utils import timezone

from apps.core.models import UUIDModel


class DailyDigest(UUIDModel):
    """Empreinte quotidienne du registre, publiée sur la page Transparence (B5)."""

    date = models.DateField("date", unique=True)
    last_seq = models.PositiveBigIntegerField("dernier numéro")
    last_hash = models.CharField("dernière empreinte", max_length=64)
    transactions_count = models.PositiveBigIntegerField("nombre de transactions")
    created_at = models.DateTimeField("créée le", default=timezone.now, editable=False)

    class Meta:
        verbose_name = "empreinte quotidienne"
        verbose_name_plural = "empreintes quotidiennes"
        ordering = ["-date"]

    def __str__(self) -> str:
        return f"{self.date:%d/%m/%Y} — n° {self.last_seq}"
