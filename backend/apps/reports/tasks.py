"""B12 — réactions aux signalements, en tâche de fond. Sans effet sur l'argent."""

from uuid import UUID

from celery import shared_task

from apps.reports import services


@shared_task(name="apps.reports.tasks.after_report_confirmed")  # type: ignore[untyped-decorator]
def after_report_confirmed(report_id: str) -> int:
    return services.tell_confirmed(UUID(report_id))


@shared_task(name="apps.reports.tasks.after_report_resolved")  # type: ignore[untyped-decorator]
def after_report_resolved(report_id: str) -> int:
    return services.tell_resolved(UUID(report_id))
