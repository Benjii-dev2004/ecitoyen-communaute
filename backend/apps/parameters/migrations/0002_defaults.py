"""B21 et A8.17 — paramètres métier par défaut, modifiables ensuite dans le back-office.

Les montants sont en FCFA entiers, les durées dans l'unité indiquée par la clé.
Une valeur déjà présente n'est jamais écrasée.
"""

from django.apps.registry import Apps
from django.db import migrations
from django.db.backends.base.schema import BaseDatabaseSchemaEditor

DEFAULTS: list[tuple[str, object, str]] = [
    ("donation.min_amount", 100, "Don minimum (FCFA)."),
    ("donation.max_amount", 1_000_000, "Don maximum (FCFA)."),
    ("vote.threshold_amount", 100_000, "Seuil de vote pour les dépenses et les projets (FCFA)."),
    ("expense.justification_days", 7, "Délai de justification d'une dépense payée (jours)."),
    ("expense.approval_days", 7, "Délai de validation d'une demande de dépense (jours)."),
    ("vote.duration_hours", 48, "Durée d'un vote (heures)."),
    (
        "vote.quorum",
        {"percent_of_verified_members": 10, "minimum_voters": 5},
        "Quorum de vote : part des membres vérifiés et nombre minimum de votants.",
    ),
    (
        "expense.direct_payment_threshold",
        50_000,
        "Au-delà de ce montant, le paiement direct au fournisseur est obligatoire (FCFA).",
    ),
    (
        "expense.cash_monthly_cap",
        50_000,
        "Plafond mensuel des retraits en espèces par quartier (FCFA).",
    ),
    ("event.checkin_radius_m", 300, "Rayon de présence autour du lieu d'une séance (mètres)."),
    ("event.min_photos", {"before": 2, "after": 2}, "Photos minimum avant et après une séance."),
    ("event.min_attendance", 5, "Présences minimum pour clôturer une séance."),
    ("report.confirmations_required", 3, "Confirmations pour qu'un signalement soit « confirmé »."),
    ("ranking.min_members", 10, "Membres minimum pour qu'un quartier soit classé."),
    (
        "ranking.weights",
        {
            "activity": 30,
            "participation": 25,
            "cleanliness": 20,
            "resolution": 15,
            "mobilization": 10,
        },
        "Pondérations du score, en pourcentage (total 100).",
    ),
    (
        "points.scale",
        {
            "EVENT_REGISTRATION": {"points": 5},
            "EVENT_ATTENDANCE": {"points": 20},
            "REPORT_CONFIRMED": {"points": 10},
            "REPORT_RESOLVED": {"points": 15},
            "REPORT_CONFIRMATION": {"points": 2},
            "DONATION": {"points": 10, "limit": 1, "per": "day"},
            "EVENT_REVIEW": {"points": 5},
            "VOUCH": {"points": 10, "limit": 5, "per": "month"},
            "VOTE": {"points": 2},
        },
        "Barème des points (A8.9). L'inscription à une séance est retirée en cas d'absence.",
    ),
    ("project.max_fundraising", 3, "Projets en collecte simultanés au maximum, par quartier."),
]


def create_defaults(apps: Apps, schema_editor: BaseDatabaseSchemaEditor) -> None:
    setting = apps.get_model("parameters", "Setting")
    for key, value, description in DEFAULTS:
        setting.objects.get_or_create(
            key=key, defaults={"value": value, "description": description}
        )


class Migration(migrations.Migration):
    dependencies = [("parameters", "0001_initial")]

    operations = [migrations.RunPython(create_defaults, migrations.RunPython.noop)]
