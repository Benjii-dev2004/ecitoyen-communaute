"""B17 — journal d'audit chaîné par empreintes, en ajout seul, comme le registre.

Chaque entrée porte l'empreinte SHA-256 de : empreinte précédente, action, type et identifiant
de l'entité, auteur, date ISO 8601 UTC, valeurs avant et après (JSON trié), séparés par « | ».
Un verrou global garantit une chaîne linéaire même avec des écritures simultanées.
"""

import hashlib
import json
from datetime import UTC, datetime
from typing import Any

from django.db import connection, transaction
from django.utils import timezone

from apps.audit.models import AuditLog

AUDIT_LOCK_KEY = 7_221_004_312


def compute_hash(
    prev_hash: str,
    action: str,
    entity_type: str,
    entity_id: str,
    actor_id: str,
    created_at: datetime,
    before: Any,
    after: Any,
) -> str:
    parts = [
        prev_hash,
        action,
        entity_type,
        entity_id,
        actor_id,
        created_at.astimezone(UTC).isoformat(),
        json.dumps(before, sort_keys=True, ensure_ascii=False),
        json.dumps(after, sort_keys=True, ensure_ascii=False),
    ]
    return hashlib.sha256("|".join(parts).encode()).hexdigest()


def record(
    action: str,
    entity_type: str,
    entity_id: str,
    *,
    actor_id: Any = None,
    before: Any = None,
    after: Any = None,
    ip: str | None = None,
) -> AuditLog:
    """Ajoute une entrée. Ne jamais y mettre de numéro complet, de code ni de jeton (B13)."""
    with transaction.atomic():
        with connection.cursor() as cursor:
            cursor.execute("SELECT pg_advisory_xact_lock(%s)", [AUDIT_LOCK_KEY])
        prev_hash = AuditLog.objects.order_by("-id").values_list("hash", flat=True).first() or ""
        created_at = timezone.now()
        actor = "" if actor_id is None else str(actor_id)
        entry = AuditLog(
            actor_id=actor_id,
            action=action,
            entity_type=entity_type,
            entity_id=str(entity_id),
            before=before,
            after=after,
            ip=ip,
            prev_hash=prev_hash,
            hash=compute_hash(
                prev_hash, action, entity_type, str(entity_id), actor, created_at, before, after
            ),
            created_at=created_at,
        )
        entry.save()
    return entry


def verify_chain() -> bool:
    """Recalcule toute la chaîne (contrôle d'intégrité, B11)."""
    prev_hash = ""
    for entry in AuditLog.objects.order_by("id").iterator():
        actor = "" if entry.actor_id is None else str(entry.actor_id)
        expected = compute_hash(
            prev_hash,
            entry.action,
            entry.entity_type,
            entry.entity_id,
            actor,
            entry.created_at,
            entry.before,
            entry.after,
        )
        if entry.prev_hash != prev_hash or entry.hash != expected:
            return False
        prev_hash = entry.hash
    return True
