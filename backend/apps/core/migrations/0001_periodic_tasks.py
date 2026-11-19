"""B21 et B11 — calendrier des tâches planifiées de Celery Beat (heures de Niamey).

Chaque tâche est créée **désactivée** : son code arrive avec l'étape du plan B22 qui la livre,
et c'est cette étape qui l'active. Beat n'envoie donc jamais une tâche encore inexistante.
"""

from django.apps.registry import Apps
from django.db import migrations
from django.db.backends.base.schema import BaseDatabaseSchemaEditor

TIMEZONE = "Africa/Niamey"

# (nom, tâche, intervalle en minutes ou None, crontab (minute, heure, jour du mois) ou None, rôle)
SCHEDULE: list[tuple[str, str, int | None, tuple[str, str, str] | None, str]] = [
    (
        "Vérification des dons en attente",
        "apps.payments.tasks.check_pending_donations",
        5,
        None,
        "Interroger l'agrégateur au-delà de 10 min ; expirer au-delà de 30 min.",
    ),
    (
        "Vérification des paiements sortants",
        "apps.payments.tasks.check_pending_payouts",
        5,
        None,
        "Même principe pour les paiements sortants.",
    ),
    (
        "Statuts des séances",
        "apps.events.tasks.update_event_statuses",
        5,
        None,
        "Passer en « en cours » à l'heure de début.",
    ),
    (
        "Rappels de séance",
        "apps.events.tasks.send_event_reminders",
        15,
        None,
        "Rappel la veille à 18 h et 1 h avant.",
    ),
    (
        "File des revues",
        "apps.events.tasks.process_review_queue",
        15,
        None,
        "Libérer les réservations de plus de 24 h ; modération au-delà de 72 h sans revue.",
    ),
    (
        "Clôture des votes",
        "apps.polls.tasks.close_polls",
        5,
        None,
        "Calculer le résultat et appliquer ses conséquences.",
    ),
    (
        "Échéances des dépenses",
        "apps.expenses.tasks.process_expense_deadlines",
        60,
        None,
        "Expirer après 7 jours ; rappel à J+5 ; « signalée » à J+7.",
    ),
    (
        "Fin de mandat",
        "apps.communities.tasks.expire_mandates",
        None,
        ("0", "1", "*"),
        "Remettre en « membre » les rôles échus et prévenir le quartier et les modérateurs.",
    ),
    (
        "Score provisoire",
        "apps.ranking.tasks.compute_provisional_scores",
        60,
        None,
        "Recalcul du score de la saison et mise à jour de Redis.",
    ),
    (
        "Clôture de saison",
        "apps.ranking.tasks.close_season",
        None,
        ("30", "0", "1"),
        "Classement final, badges, notifications, nouvelle saison.",
    ),
    (
        "Contrôle d'intégrité et empreinte du jour",
        "apps.transparency.tasks.daily_integrity_check",
        None,
        ("5", "0", "*"),
        "Vérifier la chaîne du registre et créer l'empreinte du jour.",
    ),
    (
        "Réconciliation",
        "apps.payments.tasks.reconcile",
        None,
        ("0", "2", "*"),
        "Comparer le registre et le relevé de l'agrégateur.",
    ),
    (
        "Signaux anti-triche",
        "apps.communities.tasks.detect_fraud_signals",
        None,
        ("0", "3", "*"),
        "Pics d'adhésion, comptes multiples.",
    ),
    (
        "Nettoyage",
        "apps.core.tasks.cleanup",
        None,
        ("30", "3", "*"),
        "OTP et sessions expirés, médias jamais confirmés, SMS de plus de 90 jours.",
    ),
]


def create_schedule(apps: Apps, schema_editor: BaseDatabaseSchemaEditor) -> None:
    interval_model = apps.get_model("django_celery_beat", "IntervalSchedule")
    crontab_model = apps.get_model("django_celery_beat", "CrontabSchedule")
    task_model = apps.get_model("django_celery_beat", "PeriodicTask")
    for name, task, every, cron, description in SCHEDULE:
        schedule: dict[str, object] = {}
        if every is not None:
            schedule["interval"], _ = interval_model.objects.get_or_create(
                every=every, period="minutes"
            )
        if cron is not None:
            minute, hour, day_of_month = cron
            schedule["crontab"], _ = crontab_model.objects.get_or_create(
                minute=minute,
                hour=hour,
                day_of_month=day_of_month,
                month_of_year="*",
                day_of_week="*",
                timezone=TIMEZONE,
            )
        task_model.objects.get_or_create(
            name=name,
            defaults={"task": task, "enabled": False, "description": description, **schedule},
        )


class Migration(migrations.Migration):
    dependencies = [("django_celery_beat", "0019_alter_periodictasks_options")]

    operations = [migrations.RunPython(create_schedule, migrations.RunPython.noop)]
