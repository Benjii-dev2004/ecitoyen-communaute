"""Tâches d'envoi des SMS (worker Celery)."""

import logging
from typing import Any

from celery import shared_task
from django.utils import timezone

from apps.notifications.models import SmsMessage
from apps.notifications.sms import get_sms_provider
from apps.notifications.sms_texts import otp_text
from apps.users.models import OtpCode
from apps.users.otp import derive_code

logger = logging.getLogger(__name__)


def _fail(sms: SmsMessage, reason: str) -> None:
    sms.status = SmsMessage.Status.FAILED
    sms.error = reason
    sms.save(update_fields=["status", "error"])


@shared_task(  # type: ignore[untyped-decorator]
    name="notifications.send_otp_sms", bind=True, max_retries=2, default_retry_delay=5
)
def send_otp_sms(self: Any, sms_id: str, otp_id: str) -> str:
    """Construit le texte en mémoire (code recalculé, DEC-043) puis l'envoie ; idempotente."""
    sms = SmsMessage.objects.filter(pk=sms_id).first()
    if sms is None or sms.status == SmsMessage.Status.SENT:
        return "skipped"
    otp = OtpCode.objects.filter(pk=otp_id).first()
    if otp is None or otp.consumed_at is not None or otp.expires_at <= timezone.now():
        _fail(sms, "OTP_EXPIRED")
        return "expired"
    action = None
    if otp.purpose == OtpCode.Purpose.SENSITIVE_ACTION:
        action = otp.action_scope.split(":", 1)[0]
    try:
        reference = get_sms_provider().send(
            sms.to_phone, otp_text(derive_code(otp.id), sms.locale, action)
        )
    except Exception as exc:
        _fail(sms, "PROVIDER_ERROR")
        logger.warning("sms.failed")
        if self.request.retries < self.max_retries:
            raise self.retry(exc=exc) from None
        return "failed"
    sms.status = SmsMessage.Status.SENT
    sms.provider_ref = reference
    sms.error = ""
    sms.sent_at = timezone.now()
    sms.save(update_fields=["status", "provider_ref", "error", "sent_at"])
    logger.info("sms.sent")
    return "sent"


@shared_task(  # type: ignore[untyped-decorator]
    name="notifications.send_sms", bind=True, max_retries=2, default_retry_delay=10
)
def send_sms(self: Any, sms_id: str) -> str:
    """Envoie un SMS sans secret enregistré par `queue_sms` ; idempotente."""
    sms = SmsMessage.objects.filter(pk=sms_id).first()
    if sms is None or sms.status == SmsMessage.Status.SENT:
        return "skipped"
    try:
        reference = get_sms_provider().send(sms.to_phone, sms.body)
    except Exception as exc:
        _fail(sms, "PROVIDER_ERROR")
        logger.warning("sms.failed")
        if self.request.retries < self.max_retries:
            raise self.retry(exc=exc) from None
        return "failed"
    sms.status = SmsMessage.Status.SENT
    sms.provider_ref = reference
    sms.error = ""
    sms.sent_at = timezone.now()
    sms.save(update_fields=["status", "provider_ref", "error", "sent_at"])
    logger.info("sms.sent")
    return "sent"
