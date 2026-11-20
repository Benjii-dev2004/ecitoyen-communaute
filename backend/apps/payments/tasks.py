"""Tâches des paiements (B11) et notification du simulateur (B6.1)."""

import logging
import urllib.error
import urllib.request
from typing import Any

from celery import shared_task

from apps.payments import services
from apps.payments.providers import SIGNATURE_HEADER, mock_notification_body, sign_mock
from apps.transparency.services import yesterday

logger = logging.getLogger(__name__)


@shared_task(name="apps.payments.tasks.check_pending_donations")  # type: ignore[untyped-decorator]
def check_pending_donations() -> dict[str, int]:
    """Toutes les 5 min : dons en attente depuis 10 min vérifiés, expirés après 30 min."""
    return services.check_pending()


@shared_task(name="apps.payments.tasks.reconcile")  # type: ignore[untyped-decorator]
def reconcile() -> dict[str, Any]:
    """Chaque jour à 02 h 00 (Niamey) : réconciliation de la veille avec l'agrégateur."""
    report = services.reconcile(yesterday())
    return {
        "date": report.date.isoformat(),
        "status": report.status,
        "difference": report.difference,
    }


def _post(url: str, body: bytes, headers: dict[str, str]) -> int:
    request = urllib.request.Request(url, data=body, headers=headers, method="POST")
    with urllib.request.urlopen(request, timeout=5) as response:  # noqa: S310 (adresse de config)
        return int(response.status)


@shared_task(name="payments.mock_notify")  # type: ignore[untyped-decorator]
def mock_notify(provider_ref: str, notify_url: str) -> str:
    """Le simulateur appelle lui-même l'adresse de notification, comme un vrai agrégateur.
    Si elle ne répond pas, la vérification périodique rattrape le don (B6.2, étape 6)."""
    body = mock_notification_body(provider_ref)
    headers = {"Content-Type": "application/json", SIGNATURE_HEADER: sign_mock(body)}
    try:
        return str(_post(notify_url, body, headers))
    except (urllib.error.URLError, OSError):
        logger.warning("payment.mock.notify_failed")
        return "unreachable"
