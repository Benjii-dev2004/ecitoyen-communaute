from django_otp.plugins.otp_totp.models import TOTPDevice

from apps.core.admin import BaseAdmin, ReadOnlyAdmin, admin
from apps.users.models import AuthSession, OtpCode, User


@admin.register(User)
class UserAdmin(BaseAdmin):
    list_display = ("full_name", "phone", "platform_role", "status", "points", "date_joined")
    list_filter = ("platform_role", "status", "locale", "is_staff")
    search_fields = ("full_name", "phone")
    ordering = ("-date_joined",)
    # Mot de passe (staff seulement) : commandes createsuperuser et changepassword.
    # Double authentification : commande setup_totp (DEC-052).
    exclude = ("password", "last_login")
    readonly_fields = ("points", "date_joined", "deleted_at")
    autocomplete_fields = ("avatar",)
    filter_horizontal = ("groups", "user_permissions")


@admin.register(AuthSession)
class AuthSessionAdmin(ReadOnlyAdmin):
    list_display = ("user", "created_at", "expires_at", "revoked_at")
    list_filter = ("revoked_at",)
    # L'empreinte du jeton n'est jamais affichée.
    exclude = ("refresh_token_hash",)


@admin.register(OtpCode)
class OtpCodeAdmin(ReadOnlyAdmin):
    list_display = ("purpose", "created_at", "expires_at", "consumed_at", "attempts")
    list_filter = ("purpose",)
    # Ni le numéro complet ni l'empreinte du code ne sont affichés (B13).
    exclude = ("phone", "code_hash")


# La fiche fournie par django-otp affiche la clé secrète et son QR code : remplacée par une
# fiche en lecture seule. L'enrôlement passe par la commande setup_totp (DEC-052).
if admin.site.is_registered(TOTPDevice):
    admin.site.unregister(TOTPDevice)


@admin.register(TOTPDevice)
class TotpDeviceAdmin(ReadOnlyAdmin):
    list_display = ("user", "name", "confirmed", "created_at", "last_used_at")
    list_filter = ("confirmed",)
    fields = ("user", "name", "confirmed", "created_at", "last_used_at")
