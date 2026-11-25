from django.apps import AppConfig


class ReportsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.reports"
    verbose_name = "Signalements"

    def ready(self) -> None:
        """B16 — photo du problème (auteur) et photo « après » (résolution)."""
        from apps.reports import services
        from apps.reports.models import Report
        from apps.uploads.services import TargetRule, register_target

        register_target(
            "report",
            TargetRule(
                model=Report,
                purposes=("REPORT", "AFTER"),
                authorize=services.authorize_upload,
                on_ready=services.photo_ready,
            ),
        )
