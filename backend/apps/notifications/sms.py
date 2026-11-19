"""Envoi des SMS derrière une interface (B19) ; fournisseur simulé en développement et en test.

Le fournisseur réel arrive à l'étape 15. Le simulateur n'envoie rien : en mode développement
seulement, il garde les derniers messages dans une boîte d'essai Redis de courte durée, lisible
par la route `/dev/sms-outbox`, pour se connecter sans téléphone (DEC-044).
"""

from datetime import UTC, datetime
from typing import Protocol, TypedDict
from uuid import uuid4

from django.conf import settings
from django.core.cache import cache

OUTBOX_KEY = "dev:sms-outbox"
OUTBOX_SIZE = 20
OUTBOX_TTL_SECONDS = 600


class SmsDeliveryError(Exception):
    """Échec du fournisseur ; le texte du message n'est jamais recopié dans l'erreur."""


class OutboxEntry(TypedDict):
    to: str
    body: str
    sentAt: str


class SmsProvider(Protocol):
    def send(self, to: str, body: str) -> str:
        """Envoie le SMS et renvoie la référence du fournisseur."""
        ...


class MockSmsProvider:
    def send(self, to: str, body: str) -> str:
        if settings.DEBUG:
            entry: OutboxEntry = {"to": to, "body": body, "sentAt": datetime.now(UTC).isoformat()}
            outbox: list[OutboxEntry] = cache.get(OUTBOX_KEY) or []
            cache.set(OUTBOX_KEY, [entry, *outbox][:OUTBOX_SIZE], timeout=OUTBOX_TTL_SECONDS)
        return f"mock-{uuid4().hex[:12]}"


def outbox_available() -> bool:
    return bool(settings.DEBUG) and settings.SMS_PROVIDER == "mock"


def read_outbox() -> list[OutboxEntry]:
    if not outbox_available():
        return []
    entries: list[OutboxEntry] = cache.get(OUTBOX_KEY) or []
    return entries


def get_sms_provider() -> SmsProvider:
    if settings.SMS_PROVIDER == "mock":
        return MockSmsProvider()
    raise SmsDeliveryError("provider")
