from django.conf import settings
from django.db import models
from django.utils import timezone

from apps.core.models import Locale, UUIDModel


class Notification(UUIDModel):
    """Notification dans l'application ; `data` porte le lien vers l'écran concerné."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="destinataire",
        on_delete=models.CASCADE,
        related_name="notifications",
    )
    type = models.CharField("type", max_length=50)
    title = models.CharField("titre", max_length=140)
    body = models.TextField("message")
    data = models.JSONField("lien", default=dict, blank=True)
    read_at = models.DateTimeField("lue le", null=True, blank=True)
    created_at = models.DateTimeField("créée le", default=timezone.now, editable=False)

    class Meta:
        verbose_name = "notification"
        verbose_name_plural = "notifications"
        indexes = [
            models.Index(fields=["user", "-created_at"], name="notification_user_recent_idx")
        ]

    def __str__(self) -> str:
        return self.title


class SmsMessage(UUIDModel):
    """SMS envoyé (simulé en développement). Conservé 90 jours (tâche de nettoyage, B11)."""

    class Status(models.TextChoices):
        QUEUED = "QUEUED", "En file"
        SENT = "SENT", "Envoyé"
        FAILED = "FAILED", "Échec"

    to_phone = models.CharField("destinataire", max_length=16)
    template = models.CharField("modèle", max_length=60)
    locale = models.CharField("langue", max_length=3, choices=Locale.choices, default=Locale.FR)
    body = models.TextField("texte")
    status = models.CharField("statut", max_length=6, choices=Status.choices, default=Status.QUEUED)
    provider_ref = models.CharField("référence du fournisseur", max_length=100, blank=True)
    error = models.TextField("erreur", blank=True)
    created_at = models.DateTimeField("créé le", default=timezone.now, editable=False)
    sent_at = models.DateTimeField("envoyé le", null=True, blank=True)

    class Meta:
        verbose_name = "SMS"
        verbose_name_plural = "SMS"

    def __str__(self) -> str:
        return f"{self.template} — {self.get_status_display()}"
