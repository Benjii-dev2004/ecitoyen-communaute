from django.conf import settings
from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType
from django.contrib.gis.db import models as gis_models
from django.db import models
from django.utils import timezone

from apps.core.models import UUIDModel


class Media(UUIDModel):
    """B4.10 — photo ou document. L'original reste privé ; seules ses versions sont publiées."""

    class Purpose(models.TextChoices):
        AVATAR = "AVATAR", "Photo de profil"
        COVER = "COVER", "Couverture"
        BEFORE = "BEFORE", "Photo avant"
        AFTER = "AFTER", "Photo après"
        RECEIPT = "RECEIPT", "Facture"
        QUOTE = "QUOTE", "Devis"
        REPORT = "REPORT", "Signalement"
        PROOF = "PROOF", "Preuve"
        LOGO = "LOGO", "Logo"

    class MimeType(models.TextChoices):
        JPEG = "image/jpeg", "JPEG"
        PNG = "image/png", "PNG"
        WEBP = "image/webp", "WebP"
        PDF = "application/pdf", "PDF"

    class Status(models.TextChoices):
        PENDING_UPLOAD = "PENDING_UPLOAD", "En attente d'envoi"
        PROCESSING = "PROCESSING", "En traitement"
        READY = "READY", "Prêt"
        REJECTED = "REJECTED", "Refusé"

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="propriétaire",
        on_delete=models.PROTECT,
        related_name="media",
    )
    purpose = models.CharField("usage", max_length=10, choices=Purpose.choices)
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
    original_key = models.CharField("fichier original (privé)", max_length=255)
    public_key = models.CharField("version publiée", max_length=255, blank=True)
    thumb_key = models.CharField("miniature", max_length=255, blank=True)
    mime_type = models.CharField("format", max_length=50, choices=MimeType.choices)
    size_bytes = models.PositiveBigIntegerField("taille (octets)", null=True, blank=True)
    width = models.PositiveIntegerField("largeur", null=True, blank=True)
    height = models.PositiveIntegerField("hauteur", null=True, blank=True)
    phash = models.CharField("empreinte perceptuelle", max_length=16, blank=True, db_index=True)
    exif_location = gis_models.PointField(
        "position de la photo", geography=True, null=True, blank=True
    )
    taken_at = models.DateTimeField("prise le", null=True, blank=True)
    received_at = models.DateTimeField("reçue le (serveur)", null=True, blank=True)
    status = models.CharField(
        "statut", max_length=16, choices=Status.choices, default=Status.PENDING_UPLOAD
    )
    rejection_reason = models.TextField("motif du refus", blank=True)
    created_at = models.DateTimeField("créé le", default=timezone.now, editable=False)

    class Meta:
        verbose_name = "média"
        verbose_name_plural = "médias"
        indexes = [models.Index(fields=["target_type", "target_id"], name="media_target_idx")]

    def __str__(self) -> str:
        return f"{self.get_purpose_display()} — {self.id}"
