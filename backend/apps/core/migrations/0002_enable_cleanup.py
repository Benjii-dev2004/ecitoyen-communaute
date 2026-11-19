"""B11 — active la tâche « Nettoyage », livrée avec l'authentification (étape 3)."""

from django.apps.registry import Apps
from django.db import migrations
from django.db.backends.base.schema import BaseDatabaseSchemaEditor
from django.utils import timezone

TASK = "apps.core.tasks.cleanup"


def _set_enabled(apps: Apps, enabled: bool) -> None:
    apps.get_model("django_celery_beat", "PeriodicTask").objects.filter(task=TASK).update(
        enabled=enabled
    )
    # Beat relit son calendrier quand cette date change (update() n'envoie pas de signal).
    apps.get_model("django_celery_beat", "PeriodicTasks").objects.update_or_create(
        ident=1, defaults={"last_update": timezone.now()}
    )


def enable(apps: Apps, schema_editor: BaseDatabaseSchemaEditor) -> None:
    _set_enabled(apps, True)


def disable(apps: Apps, schema_editor: BaseDatabaseSchemaEditor) -> None:
    _set_enabled(apps, False)


class Migration(migrations.Migration):
    dependencies = [("core", "0001_periodic_tasks")]

    operations = [migrations.RunPython(enable, disable)]
