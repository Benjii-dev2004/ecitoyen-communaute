from apps.core.admin import ReadOnlyAdmin, admin
from apps.transparency.models import DailyDigest


@admin.register(DailyDigest)
class DailyDigestAdmin(ReadOnlyAdmin):
    list_display = ("date", "last_seq", "last_hash", "transactions_count")
