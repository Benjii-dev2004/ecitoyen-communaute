"""A8.17 — lecture des paramètres métier, modifiables dans le back-office sans redéploiement."""

from typing import Any

from django.core.cache import cache
from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver

from apps.parameters.models import Setting

CACHE_SECONDS = 60


def _key(name: str) -> str:
    return f"setting:{name}"


def get_setting(name: str, default: Any) -> Any:
    """Valeur du paramètre, ou `default` s'il n'existe pas (cache 60 s, vidé au changement)."""
    cached = cache.get(_key(name))
    if cached is not None:
        return cached["value"]
    value = Setting.objects.filter(key=name).values_list("value", flat=True).first()
    if value is None:
        value = default
    cache.set(_key(name), {"value": value}, CACHE_SECONDS)
    return value


def get_int(name: str, default: int) -> int:
    value = get_setting(name, default)
    return value if isinstance(value, int) and not isinstance(value, bool) else default


@receiver([post_save, post_delete], sender=Setting)
def _forget(sender: type[Setting], instance: Setting, **kwargs: Any) -> None:
    cache.delete(_key(instance.key))
