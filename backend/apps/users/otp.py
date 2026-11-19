"""RG-AUTH-02 et RG-AUTH-04 — codes à 6 chiffres, jamais stockés en clair (DEC-043).

Le code est dérivé du secret serveur `OTP_PEPPER` et de l'identifiant aléatoire du `OtpCode`
(construction HMAC, comme HOTP). Ainsi :
- la base ne contient que l'empreinte HMAC-SHA256 du code (B7) ;
- la tâche d'envoi ne reçoit que l'identifiant : le code ne transite ni par Redis ni par
  les arguments Celery, et le worker le recalcule en mémoire au moment de l'envoi.
Sans le secret, ni l'identifiant ni l'empreinte ne permettent de retrouver le code.
"""

import hashlib
import hmac
from datetime import timedelta
from uuid import UUID

from django.conf import settings

CODE_TTL = timedelta(minutes=5)
MAX_ATTEMPTS = 5
CODE_DIGITS = 6


def _key() -> bytes:
    return str(settings.OTP_PEPPER).encode()


def derive_code(otp_id: UUID) -> str:
    digest = hmac.new(_key(), b"otp-code|" + otp_id.bytes, hashlib.sha256).digest()
    return str(int.from_bytes(digest[:8], "big") % 10**CODE_DIGITS).zfill(CODE_DIGITS)


def hash_code(phone: str, code: str) -> str:
    message = f"otp-hash|{phone}|{code}".encode()
    return hmac.new(_key(), message, hashlib.sha256).hexdigest()


def code_matches(phone: str, code: str, expected_hash: str) -> bool:
    """Comparaison en temps constant (B7)."""
    return hmac.compare_digest(hash_code(phone, code), expected_hash)
