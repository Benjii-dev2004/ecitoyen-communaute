"""B16 étape 3 — traitement des médias confirmés, en tâche de fond."""

from typing import Any
from uuid import UUID

from celery import shared_task

from apps.uploads import services


@shared_task(  # type: ignore[untyped-decorator]
    name="apps.uploads.tasks.process_media", bind=True, max_retries=3, default_retry_delay=30
)
def process_media(self: Any, media_id: str) -> str:
    """Idempotente : un média déjà traité n'est pas retraité."""
    try:
        media = services.process(UUID(media_id))
    except Exception as error:  # noqa: BLE001 - stockage momentanément indisponible
        raise self.retry(exc=error) from error
    return "skipped" if media is None else media.status
