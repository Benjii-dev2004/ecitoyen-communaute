from apps.core.admin import BaseAdmin, ReadOnlyAdmin, admin
from apps.users.models import AuthSession, OtpCode, User


@admin.register(User)
class UserAdmin(BaseAdmin):
    list_display = ("full_name", "phone", "platform_role", "status", "points", "date_joined")
    list_filter = ("platform_role", "status", "locale", "is_staff")
    search_fields = ("full_name", "phone")
    ordering = ("-date_joined",)
    # Les mots de passe (staff seulement) et la double authentification arrivent à l'étape 3.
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
