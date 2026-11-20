"""B5 — `python manage.py verify_ledger` : contrôle d'intégrité complet, à la demande."""

from typing import Any

from django.core.management.base import BaseCommand, CommandError

from apps.ledger.integrity import full_check
from apps.transparency.models import DailyDigest


class Command(BaseCommand):
    help = "Recalcule toute la chaîne du registre et vérifie les empreintes publiées (B5)."

    def handle(self, *args: Any, **options: Any) -> None:
        report = full_check(list(DailyDigest.objects.values_list("last_seq", "last_hash")))
        if not report.ok:
            for anomaly in report.anomalies:
                self.stderr.write(str(anomaly))
            raise CommandError(f"{len(report.anomalies)} anomalie(s) dans le registre.")
        self.stdout.write(
            self.style.SUCCESS(
                f"Registre intact : {report.checked} transaction(s), "
                f"dernière n° {report.last_seq} ({report.last_hash[:12] or '—'})."
            )
        )
