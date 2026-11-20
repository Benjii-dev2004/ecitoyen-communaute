"""B5, B11 et TRA-04 — contrôle quotidien du registre et empreinte du jour.

Chaque nuit (00 h 05, heure de Niamey), tout le registre est vérifié. S'il est intact,
l'empreinte de la journée écoulée (dernier numéro et dernière empreinte avant minuit) est
enregistrée pour être publiée sur la page Transparence. Sinon, aucune empreinte n'est publiée
et les administrateurs sont alertés aussitôt (journal d'audit, notification, journal applicatif).
"""

import logging
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from django.db import transaction
from django.utils import timezone

from apps.audit import services as audit
from apps.audit.models import AuditLog
from apps.ledger.integrity import IntegrityReport, full_check
from apps.ledger.models import LedgerTransaction
from apps.notifications.models import Notification
from apps.transparency.models import DailyDigest
from apps.users.models import User

logger = logging.getLogger(__name__)
NIAMEY = ZoneInfo("Africa/Niamey")
ALERT_ACTION = "ledger.integrity_failed"


@dataclass(frozen=True)
class DigestOutcome:
    day: date
    digest: DailyDigest | None
    report: IntegrityReport | None
    already_published: bool = False


def end_of_day(day: date) -> datetime:
    """Minuit (heure de Niamey) qui suit `day`, en UTC."""
    return datetime.combine(day + timedelta(days=1), time.min, tzinfo=NIAMEY)


def yesterday(now: datetime | None = None) -> date:
    return ((now or timezone.now()).astimezone(NIAMEY) - timedelta(days=1)).date()


def _alert(day: date, report: IntegrityReport) -> None:
    """Alerte immédiate aux administrateurs, une seule fois par journée contrôlée."""
    if AuditLog.objects.filter(action=ALERT_ACTION, entity_id=day.isoformat()).exists():
        return
    summary = [str(anomaly) for anomaly in report.anomalies[:20]]
    with transaction.atomic():
        audit.record(
            ALERT_ACTION,
            "ledger.LedgerTransaction",
            day.isoformat(),
            after={"anomalies": summary, "count": len(report.anomalies)},
        )
        admins = User.objects.filter(
            platform_role=User.Role.ADMIN, status=User.Status.ACTIVE
        ).values_list("id", flat=True)
        Notification.objects.bulk_create(
            Notification(
                user_id=admin_id,
                type="LEDGER_INTEGRITY",
                title="Anomalie dans le registre",
                body=(
                    f"Le contrôle du {day:%d/%m/%Y} a relevé {len(report.anomalies)} anomalie(s) : "
                    f"{', '.join(summary[:5])}. L'empreinte du jour n'est pas publiée."
                ),
                data={"screen": "admin", "path": "/admin/audit/auditlog/"},
            )
            for admin_id in admins
        )


def publish_daily_digest(day: date) -> DigestOutcome:
    """Idempotente : relancée pour le même jour, elle ne crée rien de plus."""
    existing = DailyDigest.objects.filter(date=day).first()
    if existing is not None:
        return DigestOutcome(day, existing, None, already_published=True)
    published = list(DailyDigest.objects.values_list("last_seq", "last_hash"))
    report = full_check(published)
    if not report.ok:
        logger.critical("ledger.integrity.failed")
        _alert(day, report)
        return DigestOutcome(day, None, report)
    until = end_of_day(day)
    last = (
        LedgerTransaction.objects.filter(created_at__lt=until)
        .order_by("-seq")
        .only("seq", "hash")
        .first()
    )
    digest, _ = DailyDigest.objects.get_or_create(
        date=day,
        defaults={
            "last_seq": last.seq if last else 0,
            "last_hash": last.hash if last else "",
            "transactions_count": LedgerTransaction.objects.filter(created_at__lt=until).count(),
        },
    )
    logger.info("ledger.integrity.ok")
    return DigestOutcome(day, digest, report)
