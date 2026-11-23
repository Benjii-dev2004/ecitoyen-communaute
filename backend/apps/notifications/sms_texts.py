"""Textes des SMS (A9) : 160 caractères au plus, sans accents (moins cher), langue du destinataire.

Le code n'apparaît que dans le texte envoyé au fournisseur, construit en mémoire par le worker.
Le texte enregistré dans `SmsMessage` remplace le code par `CODE_MASK` (RG-AUTH-04, DEC-043).
"""

import unicodedata

from django.utils import translation
from django.utils.translation import gettext as _

CODE_MASK = "******"
SMS_MAX_LENGTH = 160


def _action_label(action: str) -> str:
    labels = {
        "EXPENSE_DECISION": _("une decision sur une depense"),
        "ALLOCATION_DECISION": _("une allocation de fonds"),
        "ROLE_CHANGE": _("un changement de role"),
    }
    return labels.get(action, _("une action sensible"))


def otp_text(code: str, locale: str, action: str | None = None) -> str:
    with translation.override(locale):
        if action is None:
            text = _(
                "eCitoyen : votre code de connexion est %(code)s. Valable 5 min. "
                "Ne le donnez a personne."
            ) % {"code": code}
        else:
            text = _(
                "eCitoyen : code %(code)s pour confirmer %(action)s. Valable 5 min. "
                "Ne le donnez a personne."
            ) % {"code": code, "action": _action_label(action)}
    return text[:SMS_MAX_LENGTH]


def plain_text(text: str, limit: int) -> str:
    """Sans accents (A9 : SMS moins cher), tronqué proprement."""
    ascii_text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return ascii_text[:limit].strip()


def fcfa(amount: int) -> str:
    """« 10 000 » : espace comme séparateur de milliers (B15)."""
    return f"{amount:,}".replace(",", " ")


def event_reminder_text(title: str, hour: str, address: str, locale: str, *, tomorrow: bool) -> str:
    """SEA-03 — rappel d'une séance, la veille ou 1 h avant."""
    with translation.override(locale):
        day = _("demain") if tomorrow else _("aujourd'hui")
        text = _("eCitoyen : rappel, seance %(title)s %(day)s a %(hour)s. Lieu : %(address)s") % {
            "title": plain_text(title, 50),
            "day": day,
            "hour": hour,
            "address": plain_text(address, 40) or "-",
        }
    return text[:SMS_MAX_LENGTH]
