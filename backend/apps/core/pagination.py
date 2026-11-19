"""B10 — pagination par curseur : `cursor` et `limit` (20 par défaut, 100 au maximum).

Le curseur encode la dernière clé de tri lue (valeurs JSON en base64) : pas de décalage qui
glisse quand des lignes sont ajoutées, et une requête indexée quelle que soit la page.
"""

import base64
import binascii
import json
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from django.db.models import Model, Q, QuerySet
from django.utils.translation import gettext as _

from apps.core.errors import ApiError

DEFAULT_LIMIT = 20
MAX_LIMIT = 100


@dataclass(frozen=True)
class CursorPage[T]:
    items: list[T]
    next_cursor: str | None


def encode_cursor(values: Sequence[Any]) -> str:
    raw = json.dumps([str(value) for value in values], ensure_ascii=False).encode()
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def decode_cursor(cursor: str, size: int) -> list[str]:
    try:
        padded = cursor + "=" * (-len(cursor) % 4)
        values = json.loads(base64.urlsafe_b64decode(padded.encode()))
    except (binascii.Error, ValueError, UnicodeDecodeError):
        values = None
    if (
        not isinstance(values, list)
        or len(values) != size
        or not all(isinstance(v, str) for v in values)
    ):
        raise ApiError(
            "VALIDATION_ERROR",
            _("Cette page n’existe plus. Recommencez la recherche."),
            422,
            [{"field": "cursor", "code": "invalid"}],
        )
    return values


def paginate[M: Model](
    queryset: QuerySet[M], keys: tuple[str, str], cursor: str | None, limit: int | None
) -> CursorPage[M]:
    """Trie par (clé, identifiant unique) et renvoie une page et le curseur de la suivante."""
    size = min(max(limit or DEFAULT_LIMIT, 1), MAX_LIMIT)
    first, second = keys
    ordered = queryset.order_by(first, second)
    if cursor:
        after_first, after_second = decode_cursor(cursor, 2)
        ordered = ordered.filter(
            Q(**{f"{first}__gt": after_first})
            | Q(**{first: after_first, f"{second}__gt": after_second})
        )
    rows = list(ordered[: size + 1])
    has_more = len(rows) > size
    rows = rows[:size]
    next_cursor = None
    if has_more and rows:
        last = rows[-1]
        next_cursor = encode_cursor([getattr(last, first), getattr(last, second)])
    return CursorPage(rows, next_cursor)
