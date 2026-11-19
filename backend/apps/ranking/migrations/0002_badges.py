"""B21 et A8.9 — définitions des badges individuels.

Seules les définitions sont créées, comme le demande B21 ; leur attribution automatique est une
fonction V2 et n'est pas développée avant la fin du MVP.
"""

from django.apps.registry import Apps
from django.db import migrations
from django.db.backends.base.schema import BaseDatabaseSchemaEditor

BADGES = [
    (
        "premier-coup-de-balai",
        "Premier coup de balai",
        "Première présence validée à une séance.",
        "sparkles-outline",
        "1 présence validée",
    ),
    (
        "pilier-du-quartier",
        "Pilier du quartier",
        "Dix présences validées aux séances du quartier.",
        "home-outline",
        "10 présences validées",
    ),
    (
        "sentinelle",
        "Sentinelle",
        "Dix signalements devenus « confirmés ».",
        "eye-outline",
        "10 signalements confirmés",
    ),
    ("batisseur", "Bâtisseur", "Cinq dons, quel que soit le montant.", "hammer-outline", "5 dons"),
    (
        "juge-de-paix",
        "Juge de paix",
        "Dix revues de séance effectuées.",
        "ribbon-outline",
        "10 revues",
    ),
    (
        "ambassadeur",
        "Ambassadeur",
        "Cinq parrainages de membres devenus vérifiés.",
        "people-outline",
        "5 parrainages",
    ),
]


def create_badges(apps: Apps, schema_editor: BaseDatabaseSchemaEditor) -> None:
    badge = apps.get_model("ranking", "Badge")
    for code, name, description, icon, rule in BADGES:
        badge.objects.get_or_create(
            code=code,
            defaults={
                "name": name,
                "description": description,
                "icon": icon,
                "rule": rule,
                "for_quartier": False,
            },
        )


class Migration(migrations.Migration):
    dependencies = [("ranking", "0001_initial")]

    operations = [migrations.RunPython(create_badges, migrations.RunPython.noop)]
