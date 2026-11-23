from django.apps import AppConfig


class EventsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.events"
    verbose_name = "Séances"

    def ready(self) -> None:
        """B16 — photos « avant » et « après » jointes à une séance."""
        from apps.events import services
        from apps.events.models import Event
        from apps.uploads.services import TargetRule, register_target

        register_target(
            "event",
            TargetRule(
                model=Event,
                purposes=("BEFORE", "AFTER"),
                authorize=services.authorize_upload,
                on_ready=services.photo_ready,
            ),
        )
