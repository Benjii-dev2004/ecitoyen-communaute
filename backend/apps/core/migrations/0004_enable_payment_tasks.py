"""B11 — active la vérification des dons en attente et la réconciliation (étape 6)."""

from django.apps.registry import Apps
from django.db import migrations
from django.db.backends.base.schema import BaseDatabaseSchemaEditor
from django.utils import timezone

TASKS = ("apps.payments.tasks.check_pending_donations", "apps.payments.tasks.reconcile")


def _set_enabled(apps: Apps, enabled: bool) -> None:
    apps.get_model("django_celery_beat", "PeriodicTask").objects.filter(task__in=TASKS).update(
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
    dependencies = [("core", "0003_enable_integrity_check")]

    operations = [migrations.RunPython(enable, disable)]
