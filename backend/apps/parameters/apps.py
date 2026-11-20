from django.apps import AppConfig


class ParametersConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.parameters"
    verbose_name = "Paramètres"

    def ready(self) -> None:
        # Branche le vidage du cache des paramètres à chaque modification.
        from apps.parameters import services  # noqa: F401
