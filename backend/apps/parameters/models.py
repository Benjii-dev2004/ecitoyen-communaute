from django.conf import settings
from django.db import models


class Setting(models.Model):
    """Paramètre métier modifiable sans redéploiement (A8.17), défauts en migration 0002."""

    key = models.CharField("clé", max_length=80, primary_key=True)
    value = models.JSONField("valeur")
    description = models.TextField("description")
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="modifié par",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="+",
    )
    updated_at = models.DateTimeField("modifié le", auto_now=True)

    class Meta:
        verbose_name = "paramètre"
        verbose_name_plural = "paramètres"
        ordering = ["key"]

    def __str__(self) -> str:
        return self.key
