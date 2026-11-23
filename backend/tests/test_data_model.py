"""B4, B5, B21, B22.2 — modèle de données, protections du registre, données de démarrage."""

import importlib
from datetime import timedelta
from io import StringIO
from typing import Any
from uuid import uuid4

import pytest
from django.apps import apps
from django.contrib import admin
from django.contrib.gis.geos import Point
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import DatabaseError, IntegrityError, connection, models, transaction
from django.db.models import Sum
from django.test import Client, override_settings
from django.urls import reverse
from django.utils import timezone
from django_celery_beat.models import PeriodicTask

from apps.audit.models import AuditImmutable, AuditLog
from apps.communities.models import Vouch
from apps.events.models import Event
from apps.expenses.models import Expense
from apps.geo.models import Commune, Quartier, Region
from apps.ledger.models import (
    AccountBalance,
    LedgerAccount,
    LedgerLine,
    LedgerTransaction,
    LedgerWriteForbidden,
    ledger_writer,
)
from apps.ledger.services import (
    InsufficientFunds,
    LedgerError,
    Movement,
    balance_of,
    compute_hash,
    open_account,
    record_transaction,
    system_account,
)
from apps.parameters.models import Setting
from apps.payments.models import Donation
from apps.polls.models import PollParticipation, PollVote
from apps.ranking.models import Badge, PointEvent, QuartierScore, Season
from apps.users.models import User
from tests.helpers import login_with_totp

pytestmark = pytest.mark.django_db

PARAMETER_DEFAULTS = importlib.import_module("apps.parameters.migrations.0002_defaults").DEFAULTS


@pytest.fixture
def quartier() -> Quartier:
    commune = Commune.objects.get(name="Niamey I")
    return Quartier.objects.create(
        commune=commune, name="Quartier test", slug="quartier-test", state="OPEN"
    )


@pytest.fixture
def coffre(quartier: Quartier) -> LedgerAccount:
    return open_account("QUARTIER_COFFRE", "Coffre test", quartier_id=quartier.pk)


@pytest.fixture
def citizen() -> User:
    return User.objects.create_user(phone="+22700999001", full_name="Habitant test")


def donate(coffre: LedgerAccount, amount: int) -> LedgerTransaction:
    return record_transaction(
        type="DONATION",
        description="Don test",
        movements=[Movement(system_account("EXTERNAL_DONORS"), -amount), Movement(coffre, amount)],
    )


# Données de démarrage (B21) -------------------------------------------------------------------


def test_b21_system_accounts_settings_and_reference_data() -> None:
    for account_type in ("EXTERNAL_DONORS", "EXTERNAL_PAYEES", "PAYMENT_FEES", "PLATFORM"):
        assert LedgerAccount.objects.filter(type=account_type).count() == 1
    assert {s.key for s in Setting.objects.all()} >= {key for key, _, _ in PARAMETER_DEFAULTS}
    assert sum(Setting.objects.get(key="ranking.weights").value.values()) == 100
    assert Setting.objects.get(key="donation.min_amount").value == 100
    niamey = Region.objects.get(name="Niamey")
    assert sorted(niamey.communes.values_list("name", flat=True)) == [
        "Niamey I", "Niamey II", "Niamey III", "Niamey IV", "Niamey V",
    ]  # fmt: skip
    assert Badge.objects.count() == 6


def test_b11_scheduled_tasks_exist_but_wait_for_their_step() -> None:
    tasks = PeriodicTask.objects.exclude(name__startswith="celery.")
    assert tasks.count() == 14
    # Nettoyage (étape 3) et contrôle du registre (étape 5) ; les autres attendent leur étape.
    enabled = set(tasks.filter(enabled=True).values_list("task", flat=True))
    assert enabled == {
        "apps.core.tasks.cleanup",
        "apps.transparency.tasks.daily_integrity_check",
        "apps.payments.tasks.check_pending_donations",
        "apps.payments.tasks.reconcile",
        "apps.events.tasks.update_event_statuses",
        "apps.events.tasks.send_event_reminders",
        "apps.events.tasks.process_review_queue",
    }
    nightly = tasks.get(name="Contrôle d'intégrité et empreinte du jour")
    assert nightly.crontab is not None
    assert (nightly.crontab.minute, nightly.crontab.hour) == ("5", "0")
    assert str(nightly.crontab.timezone) == "Africa/Niamey"


# Registre (B5) ------------------------------------------------------------------------------


def test_b5_transactions_are_numbered_and_chained(coffre: LedgerAccount) -> None:
    first = donate(coffre, 10_000)
    second = donate(coffre, 2_500)
    assert (first.seq, second.seq) == (1, 2)
    assert first.prev_hash == "" and second.prev_hash == first.hash
    lines = [(str(line.account_id), line.amount) for line in second.lines.all()]
    assert second.hash == compute_hash(first.hash, 2, "DONATION", second.created_at, lines)
    assert balance_of(coffre) == 12_500
    assert AccountBalance.objects.get(account=coffre).balance == 12_500


@pytest.mark.parametrize(
    "case",
    ["one_line", "zero", "unbalanced", "float", "bool", "duplicate", "refund_reason", "type"],
)
def test_b5_invalid_transactions_are_refused(coffre: LedgerAccount, case: str) -> None:
    donors = system_account("EXTERNAL_DONORS")
    movements: list[Movement] = {
        "one_line": [Movement(coffre, 100)],
        "zero": [Movement(donors, 0), Movement(coffre, 0)],
        "unbalanced": [Movement(donors, -100), Movement(coffre, 90)],
        "float": [Movement(donors, -100.0), Movement(coffre, 100.0)],  # type: ignore[arg-type]
        "bool": [Movement(donors, -True), Movement(coffre, True)],
        "duplicate": [Movement(coffre, -100), Movement(coffre, 100)],
        "refund_reason": [Movement(coffre, -100), Movement(donors, 100)],
        "type": [Movement(donors, -100), Movement(coffre, 100)],
    }[case]
    kind = {"refund_reason": "REFUND", "type": "GIFT"}.get(case, "DONATION")
    with pytest.raises(LedgerError):
        record_transaction(type=kind, description="Refus attendu", movements=movements)
    assert not LedgerTransaction.objects.exists()


def test_b5_community_accounts_never_go_negative(coffre: LedgerAccount) -> None:
    donate(coffre, 5_000)
    with pytest.raises(InsufficientFunds) as refused:
        record_transaction(
            type="EXPENSE_PAYOUT",
            description="Paiement trop élevé",
            movements=[
                Movement(coffre, -5_001),
                Movement(system_account("EXTERNAL_PAYEES"), 5_001),
            ],
        )
    assert refused.value.code == "INSUFFICIENT_FUNDS"
    assert balance_of(coffre) == 5_000


def test_b5_only_the_ledger_service_writes_and_nothing_is_modified(coffre: LedgerAccount) -> None:
    entry = donate(coffre, 1_000)
    with pytest.raises(LedgerWriteForbidden):
        LedgerTransaction(seq=99, type="DONATION", description="Hors service", hash="x" * 64).save()
    with pytest.raises(LedgerWriteForbidden):
        entry.save()
    with pytest.raises(LedgerWriteForbidden):
        entry.delete()
    with pytest.raises(LedgerWriteForbidden):
        entry.lines.first().delete()  # type: ignore[union-attr]


@pytest.mark.parametrize(
    "statement",
    [
        "UPDATE ledger_line SET amount = amount * 2",
        "DELETE FROM ledger_line",
        "UPDATE ledger_transaction SET description = 'falsifié'",
        "DELETE FROM ledger_transaction",
    ],
)
def test_b5_database_forbids_any_change(coffre: LedgerAccount, statement: str) -> None:
    donate(coffre, 1_000)
    with (
        pytest.raises(DatabaseError, match="LEDGER_IMMUTABLE"),
        transaction.atomic(),
        connection.cursor() as cursor,
    ):
        cursor.execute(statement)
    assert balance_of(coffre) == 1_000


def test_b5_database_rejects_unbalanced_transactions(coffre: LedgerAccount) -> None:
    token = ledger_writer.set(True)
    try:
        with pytest.raises(DatabaseError, match="LEDGER_UNBALANCED"), transaction.atomic():
            entry = LedgerTransaction(seq=1, type="DONATION", description="Seul", hash="a" * 64)
            entry.save()
            LedgerLine(transaction=entry, account=coffre, amount=500).save()
            # Le déclencheur est différé : on force sa vérification sans attendre la validation.
            with connection.cursor() as cursor:
                cursor.execute("SET CONSTRAINTS ALL IMMEDIATE")
        with pytest.raises(IntegrityError), transaction.atomic():
            entry = LedgerTransaction(seq=1, type="DONATION", description="Zéro", hash="b" * 64)
            entry.save()
            LedgerLine(transaction=entry, account=coffre, amount=0).save()
    finally:
        ledger_writer.reset(token)


# Journal d'audit -----------------------------------------------------------------------------


def test_b17_audit_log_is_append_only() -> None:
    entry = AuditLog(action="ROLE_CHANGED", entity_type="Membership", entity_id="1", hash="c" * 64)
    entry.save()
    with pytest.raises(AuditImmutable):
        entry.save()
    with pytest.raises(AuditImmutable):
        entry.delete()
    with (
        pytest.raises(DatabaseError, match="AUDIT_IMMUTABLE"),
        transaction.atomic(),
        connection.cursor() as cursor,
    ):
        cursor.execute("UPDATE audit_log SET action = 'EFFACÉ'")


# Contraintes du modèle -----------------------------------------------------------------------


def test_b4_database_constraints(quartier: Quartier, coffre: LedgerAccount, citizen: User) -> None:
    now = timezone.now()
    attempts: list[Any] = [
        lambda: LedgerAccount.objects.create(type="QUARTIER_COFFRE", name="2e", quartier=quartier),
        lambda: LedgerAccount.objects.create(type="EXTERNAL_DONORS", name="Doublon"),
        lambda: LedgerAccount.objects.create(type="PROJECT", name="Sans projet"),
        lambda: Vouch.objects.create(voucher=citizen, vouchee=citizen, quartier=quartier),
        lambda: Event.objects.create(
            quartier=quartier, type="SALUBRITE", title="Trop courte", location=Point(2.1, 13.5),
            starts_at=now, ends_at=now + timedelta(minutes=10), created_by=citizen,
        ),
        lambda: Donation.objects.create(
            quartier=quartier, amount=0, total_charged=0, method="AIRTEL_MONEY", provider="mock",
            idempotency_key=uuid4(),
        ),
        lambda: Expense.objects.create(
            quartier=quartier, requested_by=citizen, amount=1_000, purpose="Sans téléphone",
            supplier_name="Fournisseur", payout_method="MOBILE_MONEY",
        ),
        lambda: Season.objects.bulk_create(
            [Season(name=f"S{i}", starts_at=now, ends_at=now + timedelta(days=30)) for i in (1, 2)]
        ),
    ]  # fmt: skip
    for attempt in attempts:
        with pytest.raises(IntegrityError), transaction.atomic():
            attempt()


def test_b4_vote_secrecy_no_link_between_voter_and_choice() -> None:
    ballot_fields = {f.name for f in PollVote._meta.get_fields()}
    assert ballot_fields == {"id", "poll", "option"}
    participation_types = {type(f) for f in PollParticipation._meta.get_fields()}
    assert models.DateTimeField not in participation_types
    assert isinstance(PollVote._meta.pk, models.UUIDField)


# Données de démonstration (B21) -------------------------------------------------------------


def test_b21_seed_demo_refuses_outside_development() -> None:
    with override_settings(DEBUG=False), pytest.raises(CommandError, match="DEBUG"):
        call_command("seed_demo", stdout=StringIO())
    with override_settings(DEBUG=True), pytest.raises(CommandError):
        call_command("seed_demo", quartiers=0, stdout=StringIO())


@override_settings(DEBUG=True)
def test_b21_seed_demo_builds_a_consistent_dataset() -> None:
    output = StringIO()
    call_command("seed_demo", quartiers=6, users=70, stdout=output)
    assert "Données de démonstration créées" in output.getvalue()
    demo = Quartier.objects.filter(slug__startswith="demo-")
    assert demo.count() == 6
    assert Donation.objects.filter(status="SUCCEEDED").exists()
    # Toutes les vérifications différées du registre passent.
    with connection.cursor() as cursor:
        cursor.execute("SET CONSTRAINTS ALL IMMEDIATE")
    assert not AccountBalance.objects.filter(
        account__type__in=["QUARTIER_COFFRE", "PROJECT"], balance__lt=0
    ).exists()
    previous = ""
    for entry in LedgerTransaction.objects.order_by("seq").prefetch_related("lines"):
        lines = [(str(line.account_id), line.amount) for line in entry.lines.all()]
        assert entry.prev_hash == previous
        assert entry.hash == compute_hash(previous, entry.seq, entry.type, entry.created_at, lines)
        previous = entry.hash
    assert Season.objects.filter(status="ACTIVE").count() == 1
    assert QuartierScore.objects.filter(season__status="CLOSED", is_final=True).count() == 6
    assert PollVote.objects.count() == PollParticipation.objects.count()
    for user in User.objects.filter(point_events__isnull=False).distinct()[:20]:
        total = user.point_events.aggregate(total=Sum("points"))["total"]
        assert user.points == max(0, total)
    for model in apps.get_models():
        if model.__module__.startswith("apps.") and model._meta.managed:
            sample = model._default_manager.first()
            if sample is not None:
                assert str(sample)
    second = StringIO()
    call_command("seed_demo", stdout=second)
    assert "déjà présentes" in second.getvalue()
    assert demo.count() == 6


# Back-office (A11.4) --------------------------------------------------------------------------


@pytest.mark.urls("tests.admin_urls")
@override_settings(DEBUG=True)
def test_a11_back_office_lists_every_entity_and_ledger_stays_read_only(client: Client) -> None:
    call_command("seed_demo", quartiers=3, users=40, stdout=StringIO())
    staff = User.objects.create_superuser(
        phone="+22700999999", full_name="Admin", password="x" * 20
    )
    login_with_totp(client, staff)
    for model in admin.site._registry:
        if not model.__module__.startswith("apps."):
            continue
        opts = model._meta
        changelist = reverse(f"admin:{opts.app_label}_{opts.model_name}_changelist")
        assert client.get(changelist).status_code == 200, changelist
        sample = model._default_manager.first()
        if sample is not None:
            change = reverse(f"admin:{opts.app_label}_{opts.model_name}_change", args=[sample.pk])
            assert client.get(change).status_code == 200, change
    read_only: list[type[models.Model]] = [
        LedgerTransaction, LedgerAccount, AuditLog, Donation, PollVote, PointEvent,
    ]  # fmt: skip
    for model in read_only:
        add = reverse(f"admin:{model._meta.app_label}_{model._meta.model_name}_add")
        assert client.get(add).status_code == 403, add
    entry = LedgerTransaction.objects.first()
    assert entry is not None
    url = reverse("admin:ledger_ledgertransaction_change", args=[entry.pk])
    client.post(url, {"description": "falsifié"})
    entry.refresh_from_db()
    assert entry.description != "falsifié"
