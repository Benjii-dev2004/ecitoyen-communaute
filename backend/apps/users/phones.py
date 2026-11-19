"""RG-AUTH-01 et AUTH-04 — numéros au format international E.164, masqués dans les sorties (B13)."""

import re

import phonenumbers

NIGER_PREFIX = "+227"
_SEPARATORS = re.compile(r"[\s.\-()/]")
_NIGER = re.compile(r"\+227\d{8}")
_E164 = re.compile(r"\+[1-9]\d{7,14}")


class InvalidPhone(ValueError):
    """Numéro impossible à normaliser ; le numéro saisi n'est jamais recopié dans l'erreur."""


def normalize_phone(raw: str) -> str:
    """Renvoie le numéro en E.164.

    - Niger : +227 suivi de 8 chiffres ; 8 chiffres sans indicatif sont considérés nigériens.
    - Diaspora : indicatif obligatoire (+ ou 00), numéro validé par `phonenumbers`.
    """
    value = _SEPARATORS.sub("", raw or "")
    if value.startswith("00"):
        value = "+" + value[2:]
    if not value.startswith("+"):
        if re.fullmatch(r"\d{8}", value):
            return NIGER_PREFIX + value
        raise InvalidPhone
    if value.startswith(NIGER_PREFIX):
        if _NIGER.fullmatch(value):
            return value
        raise InvalidPhone
    try:
        number = phonenumbers.parse(value, None)
    except phonenumbers.NumberParseException as exc:
        raise InvalidPhone from exc
    if not phonenumbers.is_valid_number(number):
        raise InvalidPhone
    formatted = phonenumbers.format_number(number, phonenumbers.PhoneNumberFormat.E164)
    if not _E164.fullmatch(formatted):
        raise InvalidPhone
    return formatted


def mask_phone(phone: str) -> str:
    """« +227 ** ** 12 34 » : indicatif et quatre derniers chiffres seulement (B13)."""
    if phone.startswith(NIGER_PREFIX):
        country = NIGER_PREFIX
    else:
        try:
            country = f"+{phonenumbers.parse(phone, None).country_code}"
        except phonenumbers.NumberParseException:
            country = "+"
    last = phone[-4:]
    return f"{country} ** ** {last[:2]} {last[2:]}"
