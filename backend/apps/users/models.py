import uuid
from typing import Any

from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.contrib.auth.models import PermissionsMixin
from django.core.validators import RegexValidator
from django.db import models
from django.utils import timezone

from apps.core.models import Locale, UUIDModel

phone_validator = RegexValidator(r"^\+[1-9][0-9]{7,14}$", "Utilisez le format international E.164.")


class UserManager(BaseUserManager["User"]):
    def create_user(self, phone: str, password: str | None = None, **extra_fields: Any) -> "User":
        user = self.model(phone=phone, **extra_fields)
        # Un citoyen se connectera par OTP ; aucun mot de passe citoyen.
        if user.is_staff:
            user.set_password(password)
        else:
            user.set_unusable_password()
        user.full_clean(exclude=["password"])
        user.save(using=self._db)
        return user

    def create_superuser(
        self, phone: str, password: str | None = None, **extra_fields: Any
    ) -> "User":
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("platform_role", User.Role.ADMIN)
        if not extra_fields["is_staff"] or not extra_fields["is_superuser"] or not password:
            raise ValueError("Un administrateur exige les droits staff et un mot de passe.")
        return self.create_user(phone, password, **extra_fields)


class User(AbstractBaseUser, PermissionsMixin):
    """B4.1 — utilisateur ; identifiant de connexion : le téléphone."""

    class Role(models.TextChoices):
        CITIZEN = "CITIZEN", "Citoyen"
        MODERATOR = "MODERATOR", "Modérateur"
        ADMIN = "ADMIN", "Administrateur"
        PARTNER = "PARTNER", "Partenaire"

    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Actif"
        SUSPENDED = "SUSPENDED", "Suspendu"
        DELETED = "DELETED", "Supprimé"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    phone = models.CharField("téléphone", max_length=16, unique=True, validators=[phone_validator])
    full_name = models.CharField("nom complet", max_length=120)
    locale = models.CharField("langue", max_length=3, choices=Locale.choices, default=Locale.FR)
    avatar = models.ForeignKey(
        "uploads.Media",
        verbose_name="photo de profil",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    platform_role = models.CharField(
        "rôle sur la plateforme", max_length=12, choices=Role.choices, default=Role.CITIZEN
    )
    status = models.CharField(
        "statut", max_length=10, choices=Status.choices, default=Status.ACTIVE
    )
    points = models.PositiveIntegerField("points", default=0)
    is_staff = models.BooleanField("accès au back-office", default=False)
    date_joined = models.DateTimeField("inscrit le", default=timezone.now)
    deleted_at = models.DateTimeField("supprimé le", null=True, blank=True)
    objects = UserManager()
    USERNAME_FIELD = "phone"
    REQUIRED_FIELDS = ["full_name"]

    class Meta:
        verbose_name = "utilisateur"
        verbose_name_plural = "utilisateurs"

    # Le statut est la source unique ; aucune seconde colonne is_active.
    @property
    def is_active(self) -> bool:  # type: ignore[override]
        return self.status == self.Status.ACTIVE

    def __str__(self) -> str:
        return self.full_name


class AuthSession(UUIDModel):
    """Session de l'application : jeton de rafraîchissement haché, rotation (B7)."""

    user = models.ForeignKey(
        User, verbose_name="utilisateur", on_delete=models.CASCADE, related_name="sessions"
    )
    refresh_token_hash = models.CharField("empreinte du jeton", max_length=64, unique=True)
    user_agent = models.CharField("navigateur ou appareil", max_length=255, blank=True)
    ip = models.GenericIPAddressField("adresse IP", null=True, blank=True)
    expires_at = models.DateTimeField("expire le")
    revoked_at = models.DateTimeField("révoquée le", null=True, blank=True)
    replaced_by = models.ForeignKey(
        "self",
        verbose_name="remplacée par",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    created_at = models.DateTimeField("créée le", default=timezone.now, editable=False)

    class Meta:
        verbose_name = "session"
        verbose_name_plural = "sessions"

    def __str__(self) -> str:
        return f"Session {self.id}"


class OtpCode(UUIDModel):
    """Code à usage unique, toujours stocké haché (RG-AUTH-04)."""

    class Purpose(models.TextChoices):
        LOGIN = "LOGIN", "Connexion"
        SENSITIVE_ACTION = "SENSITIVE_ACTION", "Action sensible"

    phone = models.CharField("téléphone", max_length=16, validators=[phone_validator])
    code_hash = models.CharField("empreinte du code", max_length=128)
    purpose = models.CharField("usage", max_length=20, choices=Purpose.choices)
    action_scope = models.CharField("action visée", max_length=60, blank=True)
    attempts = models.PositiveSmallIntegerField("tentatives", default=0)
    expires_at = models.DateTimeField("expire le")
    consumed_at = models.DateTimeField("utilisé le", null=True, blank=True)
    created_at = models.DateTimeField("créé le", default=timezone.now, editable=False)

    class Meta:
        verbose_name = "code à usage unique"
        verbose_name_plural = "codes à usage unique"
        indexes = [models.Index(fields=["phone", "created_at"], name="otp_phone_created_idx")]

    def __str__(self) -> str:
        return f"{self.get_purpose_display()} — {self.created_at:%d/%m/%Y %H:%M}"
