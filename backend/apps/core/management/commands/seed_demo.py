from typing import Any

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError, CommandParser

from apps.core.demo import DemoAlreadyLoaded, DemoOptions, seed_demo


class Command(BaseCommand):
    help = (
        "Crée les données de démonstration (B21) : quartiers fictifs autour de Niamey, habitants, "
        "rôles, dons simulés, séances, signalements, dépenses et une saison classée. "
        "Développement et recette uniquement."
    )

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("--quartiers", type=int, default=20)
        parser.add_argument("--users", type=int, default=200)
        parser.add_argument(
            "--seed", type=int, default=2026, help="Graine du hasard (reproductible)."
        )

    def handle(self, *args: Any, **options: Any) -> None:
        if not settings.DEBUG:
            raise CommandError("seed_demo refuse de s'exécuter quand DEBUG est faux.")
        demo = DemoOptions(
            quartiers=options["quartiers"], users=options["users"], seed=options["seed"]
        )
        if demo.quartiers < 1 or demo.users < 10:
            raise CommandError("Il faut au moins 1 quartier et 10 utilisateurs.")
        try:
            counts = seed_demo(demo)
        except DemoAlreadyLoaded:
            self.stdout.write(
                "Les données de démonstration sont déjà présentes : rien n'a été recréé. "
                "Le registre étant en ajout seul, repartir d'une base vide pour les recharger."
            )
            return
        summary = ", ".join(f"{count} {label}" for label, count in counts.items())
        self.stdout.write(self.style.SUCCESS(f"Données de démonstration créées : {summary}."))
