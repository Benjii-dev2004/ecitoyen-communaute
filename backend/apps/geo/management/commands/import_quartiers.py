"""B21 — `python manage.py import_quartiers fichier.csv [--dry-run]`."""

from pathlib import Path
from typing import Any

from django.core.management.base import BaseCommand, CommandError, CommandParser

from apps.geo.importer import import_quartiers


class Command(BaseCommand):
    help = "Importe ou met à jour les quartiers réels depuis un fichier CSV (B21)."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("csv", type=Path, help="Fichier CSV (UTF-8, séparateur , ou ;).")
        parser.add_argument(
            "--dry-run", action="store_true", help="Contrôle le fichier sans rien enregistrer."
        )

    def handle(self, *args: Any, **options: Any) -> None:
        path: Path = options["csv"]
        if not path.is_file():
            raise CommandError(f"Fichier introuvable : {path}")
        report = import_quartiers(path.read_text(encoding="utf-8-sig"), dry_run=options["dry_run"])
        for warning in report.warnings:
            self.stdout.write(self.style.WARNING(warning))
        if report.errors:
            for error in report.errors:
                self.stderr.write(error)
            raise CommandError(
                f"{len(report.errors)} erreur(s) : aucun quartier n'a été enregistré."
            )
        verb = "seraient" if options["dry_run"] else "ont été"
        self.stdout.write(
            self.style.SUCCESS(
                f"{report.created} quartier(s) {verb} créés, {report.updated} mis à jour, "
                f"{report.unchanged} inchangés."
            )
        )
