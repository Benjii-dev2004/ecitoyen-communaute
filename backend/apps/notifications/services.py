"""Mise en file des SMS (B4.13). L'envoi réel se fait dans le worker (B7)."""

from uuid import UUID

from django.db import transaction

from apps.notifications.models import SmsMessage
from apps.notifications.sms_texts import CODE_MASK, otp_text


def queue_otp_sms(
    *, phone: str, locale: str, otp_id: UUID, action: str | None = None
) -> SmsMessage:
    """Enregistre le SMS avec le code masqué et confie l'envoi au worker après validation."""
    template = "otp_login" if action is None else "otp_action"
    sms = SmsMessage.objects.create(
        to_phone=phone, template=template, locale=locale, body=otp_text(CODE_MASK, locale, action)
    )

    def dispatch() -> None:
        from apps.notifications.tasks import send_otp_sms

        send_otp_sms.apply_async(args=[str(sms.id), str(otp_id)], argsrepr="(identifiants)")

    transaction.on_commit(dispatch)
    return sms
