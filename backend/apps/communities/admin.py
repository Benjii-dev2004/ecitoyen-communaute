from apps.communities.models import Follow, Membership, Vouch
from apps.core.admin import BaseAdmin, admin


@admin.register(Membership)
class MembershipAdmin(BaseAdmin):
    list_display = ("user", "quartier", "role", "role_until", "verified_by", "joined_at")
    list_filter = ("role", "verified_by", "quartier")
    search_fields = ("user__full_name", "quartier__name")
    autocomplete_fields = ("user", "quartier")


@admin.register(Vouch)
class VouchAdmin(BaseAdmin):
    list_display = ("voucher", "vouchee", "quartier", "created_at")
    list_filter = ("quartier",)
    autocomplete_fields = ("voucher", "vouchee", "quartier")


@admin.register(Follow)
class FollowAdmin(BaseAdmin):
    list_display = ("user", "quartier", "created_at")
    list_filter = ("quartier",)
    autocomplete_fields = ("user", "quartier")
