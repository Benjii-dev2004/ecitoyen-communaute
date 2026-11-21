"""B10 — toute route qui crée un mouvement d'argent exige l'en-tête `Idempotency-Key` (UUID)."""

from uuid import UUID

from django.utils.translation import gettext as _

from apps.core.errors import ApiError

HEADER = "Idempotency-Key"


def parse_key(raw: str | None) -> UUID:
    try:
        return UUID(str(raw))
    except ValueError:
        raise ApiError(
            "VALIDATION_ERROR",
            _("Clé d’unicité manquante ou invalide."),
            422,
            [{"field": HEADER, "code": "invalid"}],
        ) from None
