from apps.core.admin import ReadOnlyAdmin, admin
from apps.notifications.models import Notification, SmsMessage


@admin.register(Notification)
class NotificationAdmin(ReadOnlyAdmin):
    list_display = ("title", "user", "type", "read_at", "created_at")
    list_filter = ("type",)


@admin.register(SmsMessage)
class SmsMessageAdmin(ReadOnlyAdmin):
    list_display = ("template", "locale", "status", "created_at", "sent_at")
    list_filter = ("status", "template", "locale")
    # Ni le numéro ni le texte (il peut contenir un code à usage unique) : SPEC-03.
    exclude = ("to_phone", "body")
