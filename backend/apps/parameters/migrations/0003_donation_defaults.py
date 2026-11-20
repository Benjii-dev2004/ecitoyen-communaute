"""B6.1, DON-04 et RG-DON-09 — paramètres des dons : taux de frais estimés et montants suggérés.

Taux en pourcentage du montant débité, par moyen de paiement ; à ajuster avec les tarifs réels de
l'agrégateur (étape 15). Une valeur déjà présente n'est jamais écrasée.
"""

from django.apps.registry import Apps
from django.db import migrations
from django.db.backends.base.schema import BaseDatabaseSchemaEditor

DEFAULTS: list[tuple[str, object, str]] = [
    (
        "fees.estimated_rates",
        {"AIRTEL_MONEY": 1.5, "MOOV_MONEY": 1.5, "ZAMANI_CASH": 1.5, "CARD": 1.5},
        "Frais estimés affichés avant paiement, en % du montant débité, par moyen de paiement.",
    ),
    ("donation.suggested_amounts", [500, 1000, 2000, 5000], "Montants de don suggérés (FCFA)."),
    (
        "donation.tip_suggestions",
        [100, 200, 500],
        "Contributions suggérées au fonctionnement de la plateforme (FCFA).",
    ),
]


def create_defaults(apps: Apps, schema_editor: BaseDatabaseSchemaEditor) -> None:
    setting = apps.get_model("parameters", "Setting")
    for key, value, description in DEFAULTS:
        setting.objects.get_or_create(
            key=key, defaults={"value": value, "description": description}
        )


class Migration(migrations.Migration):
    dependencies = [("parameters", "0002_defaults")]

    operations = [migrations.RunPython(create_defaults, migrations.RunPython.noop)]
