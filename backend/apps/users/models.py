import uuid
from typing import Any

from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.contrib.auth.models import PermissionsMixin
from django.core.validators import RegexValidator
from django.db import models
from django.utils import timezone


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
    phone = models.CharField(
        max_length=16,
        unique=True,
        validators=[
            RegexValidator(r"^\+[1-9][0-9]{7,14}$", "Utilisez le format international E.164.")
        ],
    )
    full_name = models.CharField(max_length=120)
    locale = models.CharField(
        max_length=3, choices=[("fr", "Français"), ("ha", "Hausa"), ("dje", "Zarma")], default="fr"
    )
    platform_role = models.CharField(max_length=12, choices=Role.choices, default=Role.CITIZEN)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.ACTIVE)
    is_staff = models.BooleanField(default=False)
    date_joined = models.DateTimeField(default=timezone.now)
    deleted_at = models.DateTimeField(null=True, blank=True)
    objects = UserManager()
    USERNAME_FIELD = "phone"
    REQUIRED_FIELDS = ["full_name"]

    # Le statut est la source unique ; aucune seconde colonne is_active.
    @property
    def is_active(self) -> bool:  # type: ignore[override]
        return self.status == self.Status.ACTIVE

    def __str__(self) -> str:
        return self.full_name
