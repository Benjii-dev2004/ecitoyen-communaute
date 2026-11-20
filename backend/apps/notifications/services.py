"""Mise en file des SMS (B4.13) et notifications dans l'application. L'envoi se fait dans le
worker, après validation de la transaction (B7, B12)."""

from typing import Any
from uuid import UUID

from django.db import transaction

from apps.notifications.models import Notification, SmsMessage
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


def queue_sms(*, phone: str, locale: str, template: str, body: str) -> SmsMessage:
    """SMS sans secret (reçu, rappel) : texte enregistré tel quel, envoyé par le worker."""
    sms = SmsMessage.objects.create(
        to_phone=phone, template=template, locale=locale, body=body[:160]
    )

    def dispatch() -> None:
        from apps.notifications.tasks import send_sms

        send_sms.apply_async(args=[str(sms.id)], argsrepr="(identifiant)")

    transaction.on_commit(dispatch)
    return sms


def notify(
    user_id: UUID, *, type: str, title: str, body: str, data: dict[str, Any]
) -> Notification:
    """Notification dans l'application (A9)."""
    return Notification.objects.create(
        user_id=user_id, type=type, title=title[:140], body=body, data=data
    )
