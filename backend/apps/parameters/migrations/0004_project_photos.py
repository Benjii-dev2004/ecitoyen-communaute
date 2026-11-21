"""RG-PRJ-05 — photos « après » minimum pour terminer un projet. Une valeur déjà présente n'est
jamais écrasée."""

from django.apps.registry import Apps
from django.db import migrations
from django.db.backends.base.schema import BaseDatabaseSchemaEditor


def create_default(apps: Apps, schema_editor: BaseDatabaseSchemaEditor) -> None:
    setting = apps.get_model("parameters", "Setting")
    setting.objects.get_or_create(
        key="project.min_after_photos",
        defaults={"value": 2, "description": "Photos « après » minimum pour terminer un projet."},
    )


class Migration(migrations.Migration):
    dependencies = [("parameters", "0003_donation_defaults")]

    operations = [migrations.RunPython(create_default, migrations.RunPython.noop)]
