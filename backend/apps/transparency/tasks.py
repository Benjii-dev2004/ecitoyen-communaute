"""Tâche planifiée du registre (B11) : contrôle d'intégrité et empreinte du jour."""

from typing import Any

from celery import shared_task

from apps.transparency.services import publish_daily_digest, yesterday


@shared_task(name="apps.transparency.tasks.daily_integrity_check")  # type: ignore[untyped-decorator]
def daily_integrity_check() -> dict[str, Any]:
    """Chaque jour à 00 h 05 (Niamey) : contrôle le registre, publie l'empreinte de la veille."""
    outcome = publish_daily_digest(yesterday())
    return {
        "date": outcome.day.isoformat(),
        "published": outcome.digest is not None,
        "alreadyPublished": outcome.already_published,
        "anomalies": len(outcome.report.anomalies) if outcome.report else 0,
    }
