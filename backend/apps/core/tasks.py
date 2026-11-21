from datetime import timedelta

from celery import shared_task
from django.utils import timezone

from apps.notifications.models import SmsMessage
from apps.uploads import services as uploads
from apps.users.models import AuthSession, OtpCode

SMS_RETENTION = timedelta(days=90)
# Garder une heure d'OTP expirés : bien plus que la fenêtre des limites d'envoi (15 min).
OTP_RETENTION = timedelta(hours=1)


@shared_task(name="core.ping")  # type: ignore[untyped-decorator]
def ping() -> str:
    return "pong"


@shared_task(name="apps.core.tasks.cleanup")  # type: ignore[untyped-decorator]
def cleanup() -> dict[str, int]:
    """B11 — nettoyage quotidien, idempotent : OTP et sessions expirés, SMS de plus de 90 jours,
    médias jamais confirmés (24 h) et médias refusés (30 jours, B16)."""
    now = timezone.now()
    otp, _ = OtpCode.objects.filter(expires_at__lt=now - OTP_RETENTION).delete()
    sessions, _ = AuthSession.objects.filter(expires_at__lt=now).delete()
    sms, _ = SmsMessage.objects.filter(created_at__lt=now - SMS_RETENTION).delete()
    media = uploads.cleanup(now)
    return {
        "otp": otp,
        "sessions": sessions,
        "sms": sms,
        "media": media["pending"] + media["rejected"],
    }
