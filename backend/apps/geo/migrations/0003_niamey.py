"""B21 — région de Niamey et ses cinq communes, présentes aussi en production.

Les quartiers réels arrivent par `import_quartiers` (étape 4), à partir du fichier du porteur.
Le code de région reste vide : la spécification ne fixe pas de nomenclature.
"""

from django.apps.registry import Apps
from django.db import migrations
from django.db.backends.base.schema import BaseDatabaseSchemaEditor

COMMUNES = ["Niamey I", "Niamey II", "Niamey III", "Niamey IV", "Niamey V"]


def create_niamey(apps: Apps, schema_editor: BaseDatabaseSchemaEditor) -> None:
    region_model = apps.get_model("geo", "Region")
    commune_model = apps.get_model("geo", "Commune")
    region, _ = region_model.objects.get_or_create(name="Niamey")
    for name in COMMUNES:
        commune_model.objects.get_or_create(region=region, name=name)


class Migration(migrations.Migration):
    dependencies = [("geo", "0002_initial")]

    operations = [migrations.RunPython(create_niamey, migrations.RunPython.noop)]
