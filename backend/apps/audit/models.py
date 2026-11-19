"""B4.14 et B17 — journal d'audit chaîné, en ajout seul.

Une entrée n'est jamais modifiée ni supprimée : le modèle le refuse et les déclencheurs SQL de la
migration 0002 l'interdisent aussi au niveau de la base.
"""

from typing import Any

from django.conf import settings
from django.db import models
from django.utils import timezone


class AuditImmutable(Exception):
    """Toute modification ou suppression du journal d'audit est refusée."""


class AuditLog(models.Model):
    id = models.BigAutoField(primary_key=True)
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="auteur",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="+",
    )
    action = models.CharField("action", max_length=60)
    entity_type = models.CharField("type d'entité", max_length=60)
    entity_id = models.CharField("identifiant", max_length=64)
    before = models.JSONField("avant", null=True, blank=True)
    after = models.JSONField("après", null=True, blank=True)
    ip = models.GenericIPAddressField("adresse IP", null=True, blank=True)
    prev_hash = models.CharField("empreinte précédente", max_length=64, blank=True)
    hash = models.CharField("empreinte", max_length=64, unique=True)
    created_at = models.DateTimeField("le", default=timezone.now, editable=False)

    class Meta:
        db_table = "audit_log"
        verbose_name = "entrée du journal d'audit"
        verbose_name_plural = "journal d'audit"
        ordering = ["-id"]
        indexes = [models.Index(fields=["entity_type", "entity_id"], name="audit_entity_idx")]

    def save(self, *args: Any, **kwargs: Any) -> None:
        if not self._state.adding:
            raise AuditImmutable("Le journal d'audit est en ajout seul : aucune modification.")
        super().save(*args, **kwargs)

    def delete(self, *args: Any, **kwargs: Any) -> tuple[int, dict[str, int]]:
        raise AuditImmutable("Le journal d'audit est en ajout seul : aucune suppression.")

    def __str__(self) -> str:
        return f"{self.action} — {self.entity_type} {self.entity_id}"
