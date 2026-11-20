"""B6.1 — couche d'abstraction des paiements : le code métier ne connaît aucun agrégateur.

`MockPaymentProvider` est le simulateur du développement, des tests et de la recette :
- succès quelques secondes après l'initiation (`PAYMENT_MOCK_DELAY_SECONDS`, 5 par défaut) ;
- échec si le montant débité se termine par 13 ;
- jamais de réponse si le montant se termine par 99 (pour tester l'expiration) ;
- frais de 1,5 % arrondis à l'entier supérieur ;
- il appelle lui-même l'adresse de notification locale, avec une signature HMAC.
L'implémentation iPayMoney arrive à l'étape 15, derrière la même interface.
"""

import hashlib
import hmac
import json
from dataclasses import dataclass
from datetime import UTC, date, datetime
from typing import Literal, Protocol
from uuid import uuid4
from zoneinfo import ZoneInfo

from django.conf import settings
from django.core.cache import cache
from django.utils import timezone

PaymentState = Literal["PENDING", "SUCCEEDED", "FAILED"]
NIAMEY = ZoneInfo("Africa/Niamey")
MOCK_FEE_PER_MILLE = 15
MOCK_TTL_SECONDS = 8 * 24 * 3600
SIGNATURE_HEADER = "X-Mock-Signature"


class PaymentProviderError(Exception):
    """L'agrégateur n'a pas pu traiter la demande ; aucun détail personnel n'y figure."""


@dataclass(frozen=True)
class PaymentInit:
    provider_ref: str
    payment_url: str | None = None


@dataclass(frozen=True)
class PaymentStatus:
    state: PaymentState
    fee: int | None = None


@dataclass(frozen=True)
class ProviderNotification:
    signature_ok: bool
    event_id: str
    provider_ref: str


@dataclass(frozen=True)
class StatementLine:
    provider_ref: str
    method: str
    amount: int


class PaymentProvider(Protocol):
    code: str

    def initiate(
        self,
        *,
        reference: str,
        amount: int,
        method: str,
        phone: str,
        description: str,
        notify_url: str,
    ) -> PaymentInit: ...

    def check(self, provider_ref: str) -> PaymentStatus: ...

    def parse_notification(self, headers: dict[str, str], body: bytes) -> ProviderNotification: ...

    def statement(self, day: date) -> list[StatementLine]: ...


def mock_fee(amount: int) -> int:
    return (amount * MOCK_FEE_PER_MILLE + 999) // 1000


def _mock_secret() -> bytes:
    return hmac.new(settings.SECRET_KEY.encode(), b"mock-payment-webhook", hashlib.sha256).digest()


def sign_mock(body: bytes) -> str:
    return hmac.new(_mock_secret(), body, hashlib.sha256).hexdigest()


class MockPaymentProvider:
    code = "mock"

    def initiate(
        self,
        *,
        reference: str,
        amount: int,
        method: str,
        phone: str,
        description: str,
        notify_url: str,
    ) -> PaymentInit:
        provider_ref = f"MOCK-{uuid4().hex[:16].upper()}"
        created = timezone.now()
        cache.set(
            f"mockpay:{provider_ref}",
            {
                "amount": amount,
                "method": method,
                "created": created.isoformat(),
                "reference": reference,
            },
            MOCK_TTL_SECONDS,
        )
        day_key = f"mockpay:day:{created.astimezone(NIAMEY).date().isoformat()}"
        cache.set(day_key, [*(cache.get(day_key) or []), provider_ref], MOCK_TTL_SECONDS)
        if not str(amount).endswith("99"):
            from apps.payments.tasks import mock_notify

            mock_notify.apply_async(
                args=[provider_ref, notify_url], countdown=settings.PAYMENT_MOCK_DELAY_SECONDS
            )
        return PaymentInit(provider_ref)

    def check(self, provider_ref: str) -> PaymentStatus:
        data = cache.get(f"mockpay:{provider_ref}")
        if data is None:
            raise PaymentProviderError("unknown")
        amount = int(data["amount"])
        elapsed = (timezone.now() - datetime.fromisoformat(data["created"])).total_seconds()
        if str(amount).endswith("99") or elapsed < settings.PAYMENT_MOCK_DELAY_SECONDS:
            return PaymentStatus("PENDING")
        if str(amount).endswith("13"):
            return PaymentStatus("FAILED")
        return PaymentStatus("SUCCEEDED", mock_fee(amount))

    def parse_notification(self, headers: dict[str, str], body: bytes) -> ProviderNotification:
        try:
            payload = json.loads(body)
            event_id, provider_ref = str(payload["event_id"]), str(payload["provider_ref"])
        except (ValueError, KeyError, TypeError) as exc:
            raise PaymentProviderError("payload") from exc
        signature = headers.get(SIGNATURE_HEADER, "")
        return ProviderNotification(
            hmac.compare_digest(signature, sign_mock(body)), event_id[:100], provider_ref[:100]
        )

    def statement(self, day: date) -> list[StatementLine]:
        lines = []
        for provider_ref in cache.get(f"mockpay:day:{day.isoformat()}") or []:
            data = cache.get(f"mockpay:{provider_ref}")
            if data and self.check(provider_ref).state == "SUCCEEDED":
                lines.append(StatementLine(provider_ref, data["method"], int(data["amount"])))
        return lines


def mock_notification_body(provider_ref: str) -> bytes:
    return json.dumps(
        {
            "event_id": f"evt-{provider_ref}",
            "provider_ref": provider_ref,
            "sent_at": datetime.now(UTC).isoformat(),
        }
    ).encode()


def get_payment_provider(code: str | None = None) -> PaymentProvider:
    wanted = code or settings.PAYMENT_PROVIDER
    if wanted == "mock":
        return MockPaymentProvider()
    raise PaymentProviderError("provider")
