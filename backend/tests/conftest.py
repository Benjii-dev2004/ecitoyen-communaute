from collections.abc import Iterator
from typing import Any
from uuid import uuid4

import pytest

from config.celery import app


@pytest.fixture(autouse=True)
def isolated_cache(settings: Any) -> None:
    """Cache mémoire propre à chaque test : limites de débit et jetons d'action isolés."""
    settings.CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
            "LOCATION": f"tests-{uuid4()}",
        }
    }


@pytest.fixture
def eager_celery() -> Iterator[None]:
    """Les tâches s'exécutent dans le test (avec django_capture_on_commit_callbacks)."""
    previous = app.conf.task_always_eager, app.conf.task_eager_propagates
    app.conf.task_always_eager, app.conf.task_eager_propagates = True, True
    yield
    app.conf.task_always_eager, app.conf.task_eager_propagates = previous


@pytest.fixture(autouse=True)
def memory_media_storage(settings: Any) -> Iterator[Any]:
    """Médias en mémoire : aucun envoi vers MinIO pendant les tests (B16)."""
    from apps.uploads.storage import MEMORY_STORAGE

    settings.MEDIA_STORAGE = "memory"
    MEMORY_STORAGE.clear()
    yield MEMORY_STORAGE
    MEMORY_STORAGE.clear()
