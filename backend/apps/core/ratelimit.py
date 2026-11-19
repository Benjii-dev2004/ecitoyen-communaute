"""Limites de débit stockées dans Redis (B13).

Fenêtre fixe : simple, atomique (`incr`) et suffisante pour freiner les abus. La clé ne contient
jamais de donnée en clair : l'identifiant (adresse IP, numéro…) est remplacé par son empreinte.
"""

import hashlib
import time
from dataclasses import dataclass

from django.core.cache import cache


@dataclass(frozen=True)
class RateResult:
    allowed: bool
    retry_after: int


def _digest(identifier: str) -> str:
    return hashlib.sha256(identifier.encode()).hexdigest()[:32]


def hit(scope: str, identifier: str, limit: int, window_seconds: int) -> RateResult:
    """Compte une demande ; refuse au-delà de `limit` demandes par fenêtre."""
    now = int(time.time())
    window_start = now - now % window_seconds
    key = f"rl:{scope}:{_digest(identifier)}:{window_start}"
    cache.add(key, 0, timeout=window_seconds + 5)
    try:
        count = cache.incr(key)
    except ValueError:  # Clé expirée entre add et incr : nouvelle fenêtre.
        cache.set(key, 1, timeout=window_seconds + 5)
        count = 1
    retry_after = max(1, window_start + window_seconds - now)
    return RateResult(allowed=count <= limit, retry_after=retry_after)


def client_ip(meta: dict[str, object]) -> str:
    """Adresse du client. Derrière le proxy de production (étape 15), régler ce point (DEC-047)."""
    value = meta.get("REMOTE_ADDR")
    return value if isinstance(value, str) and value else "unknown"
