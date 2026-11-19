"""AUTH-08 et RG-ROL-06 — back-office : téléphone + mot de passe + code TOTP, toujours (DEC-052).

Le site Unfold est remplacé par `StaffAdminSite` (voir `admin_config.py`) : aucune page n'est
accessible sans une double authentification vérifiée dans la session, y compris en développement.
"""

from typing import Any

from django import forms
from django.contrib.auth.base_user import AbstractBaseUser
from django.http import HttpRequest
from django.utils.translation import gettext_lazy as _
from django_otp.forms import OTPAuthenticationFormMixin
from django_otp.plugins.otp_totp.models import TOTPDevice
from unfold.forms import AuthenticationForm
from unfold.sites import UnfoldAdminSite
from unfold.widgets import BASE_INPUT_CLASSES


class StaffLoginForm(OTPAuthenticationFormMixin, AuthenticationForm):  # type: ignore[misc]
    otp_token = forms.CharField(
        label=_("Code de l’application d’authentification"),
        required=False,
        max_length=6,
        widget=forms.TextInput(
            attrs={
                "autocomplete": "one-time-code",
                "inputmode": "numeric",
                "pattern": "[0-9]{6}",
                "class": " ".join(BASE_INPUT_CLASSES),
            }
        ),
    )
    otp_error_messages = {
        **OTPAuthenticationFormMixin.otp_error_messages,
        "token_required": _("Saisissez le code à 6 chiffres de votre application."),
        "invalid_token": _("Code incorrect. Vérifiez l’heure de votre téléphone et réessayez."),
        "device_required": _(
            "Aucune application d’authentification n’est configurée pour ce compte "
            "(commande setup_totp)."
        ),
        "verification_not_allowed": _("Vérification momentanément bloquée. Réessayez plus tard."),
    }

    def __init__(self, request: HttpRequest | None = None, *args: Any, **kwargs: Any) -> None:
        super().__init__(request, *args, **kwargs)
        self.fields["username"].label = _("Téléphone (format international)")

    def clean(self) -> dict[str, Any]:
        cleaned: dict[str, Any] = super().clean()
        self.clean_otp(self.get_user())
        return cleaned

    def _chosen_device(self, user: AbstractBaseUser) -> TOTPDevice | None:
        """Un seul appareil TOTP confirmé par compte du staff (commande setup_totp)."""
        return (
            TOTPDevice.objects.select_for_update()
            .filter(user=user, confirmed=True)
            .order_by("id")
            .first()
        )


class StaffAdminSite(UnfoldAdminSite):  # type: ignore[misc]
    login_form = StaffLoginForm
    login_template = "admin/staff_login.html"

    def has_permission(self, request: HttpRequest) -> bool:
        user = request.user
        is_verified = getattr(user, "is_verified", None)
        return bool(user.is_active and user.is_staff and callable(is_verified) and is_verified())
