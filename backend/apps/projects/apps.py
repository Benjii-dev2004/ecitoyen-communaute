from django.apps import AppConfig


class ProjectsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.projects"
    verbose_name = "Projets"

    def ready(self) -> None:
        """B16 — photos de couverture, « avant » et « après » jointes à un projet."""
        from apps.projects import services
        from apps.projects.models import Project
        from apps.uploads.services import TargetRule, register_target

        register_target(
            "project",
            TargetRule(
                model=Project,
                purposes=("COVER", "BEFORE", "AFTER"),
                authorize=services.authorize_upload,
            ),
        )
