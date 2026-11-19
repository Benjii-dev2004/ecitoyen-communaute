"""B21 — comptes système du registre, un seul de chaque type, présents aussi en production."""

from django.apps.registry import Apps
from django.db import migrations
from django.db.backends.base.schema import BaseDatabaseSchemaEditor

SYSTEM_ACCOUNTS = [
    ("EXTERNAL_DONORS", "Donateurs (monde extérieur)"),
    ("EXTERNAL_PAYEES", "Fournisseurs (monde extérieur)"),
    ("PAYMENT_FEES", "Frais de paiement"),
    ("PLATFORM", "Contributions à la plateforme"),
]


def create_accounts(apps: Apps, schema_editor: BaseDatabaseSchemaEditor) -> None:
    account = apps.get_model("ledger", "LedgerAccount")
    for account_type, name in SYSTEM_ACCOUNTS:
        account.objects.get_or_create(type=account_type, defaults={"name": name})


class Migration(migrations.Migration):
    dependencies = [("ledger", "0003_protections")]

    # Pas de retour arrière : un compte du registre n'est jamais supprimé.
    operations = [migrations.RunPython(create_accounts, migrations.RunPython.noop)]
