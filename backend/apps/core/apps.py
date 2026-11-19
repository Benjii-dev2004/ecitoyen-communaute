from django.apps import AppConfig
from django.conf import locale

# Django ne connaît pas le haoussa ni le zarma : sans ces fiches, toute page qui liste les langues
# (le sélecteur du back-office par exemple) échoue sur « Unknown language code ha » (B15).
EXTRA_LANG_INFO = {
    "ha": {"bidi": False, "code": "ha", "name": "Hausa", "name_local": "Hausa"},
    "dje": {"bidi": False, "code": "dje", "name": "Zarma", "name_local": "Zarma"},
}


class CoreConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.core"

    def ready(self) -> None:
        for code, info in EXTRA_LANG_INFO.items():
            locale.LANG_INFO.setdefault(code, info)
