"""B11 — active « Contrôle d'intégrité et empreinte du jour », livrée avec le registre (étape 5)."""

from django.apps.registry import Apps
from django.db import migrations
from django.db.backends.base.schema import BaseDatabaseSchemaEditor
from django.utils import timezone

TASK = "apps.transparency.tasks.daily_integrity_check"


def _set_enabled(apps: Apps, enabled: bool) -> None:
    apps.get_model("django_celery_beat", "PeriodicTask").objects.filter(task=TASK).update(
        enabled=enabled
    )
    apps.get_model("django_celery_beat", "PeriodicTasks").objects.update_or_create(
        ident=1, defaults={"last_update": timezone.now()}
    )


def enable(apps: Apps, schema_editor: BaseDatabaseSchemaEditor) -> None:
    _set_enabled(apps, True)


def disable(apps: Apps, schema_editor: BaseDatabaseSchemaEditor) -> None:
    _set_enabled(apps, False)


class Migration(migrations.Migration):
    dependencies = [("core", "0002_enable_cleanup")]

    operations = [migrations.RunPython(enable, disable)]
