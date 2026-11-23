"""B11 et B12 — tâches planifiées des séances et réactions en tâche de fond. Toutes idempotentes
ou sans effet sur l'argent."""

from uuid import UUID

from celery import shared_task

from apps.events import services


@shared_task(name="apps.events.tasks.update_event_statuses")  # type: ignore[untyped-decorator]
def update_event_statuses() -> int:
    return services.advance_statuses()


@shared_task(name="apps.events.tasks.send_event_reminders")  # type: ignore[untyped-decorator]
def send_event_reminders() -> dict[str, int]:
    return services.send_reminders()


@shared_task(name="apps.events.tasks.process_review_queue")  # type: ignore[untyped-decorator]
def process_review_queue() -> dict[str, int]:
    return services.process_reviews()


@shared_task(name="apps.events.tasks.after_event_created")  # type: ignore[untyped-decorator]
def after_event_created(event_id: str) -> int:
    return services.tell_new_event(UUID(event_id))


@shared_task(name="apps.events.tasks.after_event_closed")  # type: ignore[untyped-decorator]
def after_event_closed(event_id: str) -> int:
    return services.tell_reviewers(UUID(event_id))


@shared_task(name="apps.events.tasks.after_event_decided")  # type: ignore[untyped-decorator]
def after_event_decided(event_id: str) -> int:
    return services.tell_decision(UUID(event_id))
