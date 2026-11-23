"""B11 — active les tâches des séances : statuts, rappels et file des revues (étape 8)."""

from django.apps.registry import Apps
from django.db import migrations
from django.db.backends.base.schema import BaseDatabaseSchemaEditor
from django.utils import timezone

TASKS = (
    "apps.events.tasks.update_event_statuses",
    "apps.events.tasks.send_event_reminders",
    "apps.events.tasks.process_review_queue",
)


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
    dependencies = [("core", "0004_enable_payment_tasks")]

    operations = [migrations.RunPython(enable, disable)]
