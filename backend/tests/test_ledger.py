"""B5, B11, B20 et B22.5 — registre : intégrité, empreinte quotidienne et écritures simultanées."""

import threading
from collections.abc import Callable
from datetime import timedelta
from io import StringIO
from typing import Any

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import connection, transaction
from django.utils import timezone

from apps.audit.models import AuditLog
from apps.geo.models import Commune, Quartier
from apps.ledger.integrity import full_check, verify_chain
from apps.ledger.models import LedgerAccount, LedgerTransaction
from apps.ledger.services import (
    InsufficientFunds,
    Movement,
    balance_of,
    open_account,
    record_transaction,
    system_account,
)
from apps.notifications.models import Notification
from apps.transparency.models import DailyDigest
from apps.transparency.services import end_of_day, publish_daily_digest, yesterday
from apps.transparency.tasks import daily_integrity_check
from apps.users.models import User


def niamey_today() -> Any:
    return yesterday() + timedelta(days=1)


def make_coffre(name: str = "Registre") -> LedgerAccount:
    quartier = Quartier.objects.create(
        commune=Commune.objects.get(name="Niamey I"), name=name, slug=name.lower().replace(" ", "-")
    )
    return open_account(
        LedgerAccount.Type.QUARTIER_COFFRE, f"Coffre — {name}", quartier_id=quartier.pk
    )


def donate(coffre: LedgerAccount, amount: int) -> LedgerTransaction:
    donors = system_account(LedgerAccount.Type.EXTERNAL_DONORS)
    return record_transaction(
        type=LedgerTransaction.Type.DONATION,
        description="Don",
        movements=[Movement(donors, -amount), Movement(coffre, amount)],
    )


def pay(coffre: LedgerAccount, amount: int) -> LedgerTransaction:
    payees = system_account(LedgerAccount.Type.EXTERNAL_PAYEES)
    return record_transaction(
        type=LedgerTransaction.Type.EXPENSE_PAYOUT,
        description="Paiement fournisseur",
        movements=[Movement(coffre, -amount), Movement(payees, amount)],
    )


def bypass_triggers(statement: str, params: list[Any] | None = None) -> None:
    """Simule une falsification directe en base (déclencheurs contournés, superutilisateur)."""
    with transaction.atomic(), connection.cursor() as cursor:
        # Les contrôles différés des écritures normales passent d'abord, comme à leur validation.
        cursor.execute("SET CONSTRAINTS ALL IMMEDIATE")
        cursor.execute("SET LOCAL session_replication_role = replica")
        cursor.execute(statement, params or [])


# Contrôle d'intégrité (B5) ---------------------------------------------------------------------


@pytest.mark.django_db
def test_b5_intact_chain_is_verified_end_to_end() -> None:
    coffre = make_coffre()
    entries = [donate(coffre, 10_000), donate(coffre, 2_500), pay(coffre, 4_000)]
    report = full_check()
    assert report.ok and report.checked == 3
    assert (report.last_seq, report.last_hash) == (entries[-1].seq, entries[-1].hash)
    assert [entry.seq for entry in entries] == [1, 2, 3]
    assert entries[1].prev_hash == entries[0].hash
    assert balance_of(coffre) == 8_500


@pytest.mark.django_db
@pytest.mark.parametrize(
    "tampering,expected",
    [
        (
            "UPDATE ledger_line SET amount = amount * 2 "
            "WHERE transaction_id = %(second)s AND amount > 0",
            {"HASH_MISMATCH", "UNBALANCED"},
        ),
        (
            "UPDATE ledger_transaction SET hash = repeat('0', 64) WHERE id = %(second)s",
            {"HASH_MISMATCH", "BROKEN_LINK"},
        ),
        (
            "UPDATE ledger_transaction SET type = 'MATCHING' WHERE id = %(second)s",
            {"HASH_MISMATCH"},
        ),
        ("DELETE FROM ledger_line WHERE transaction_id = %(second)s", {"TOO_FEW_LINES"}),
        (
            "DELETE FROM ledger_line WHERE transaction_id = %(second)s; "
            "DELETE FROM ledger_transaction WHERE id = %(second)s",
            {"SEQ_GAP", "BROKEN_LINK"},
        ),
    ],
)
def test_b5_any_tampering_is_detected(tampering: str, expected: set[str]) -> None:
    coffre = make_coffre()
    donate(coffre, 10_000)
    second = donate(coffre, 3_000)
    donate(coffre, 1_000)
    assert full_check().ok
    for statement in tampering.split("; "):
        bypass_triggers(statement % {"second": f"'{second.id}'"})
    report = full_check()
    assert not report.ok
    assert expected <= {anomaly.code for anomaly in report.anomalies}
    assert any(anomaly.seq in (2, 3) for anomaly in report.anomalies)


@pytest.mark.django_db
def test_b5_negative_community_balance_is_detected() -> None:
    coffre = make_coffre()
    entry = donate(coffre, 1_000)
    bypass_triggers(
        "UPDATE ledger_line SET amount = -amount WHERE transaction_id = %s", [str(entry.id)]
    )
    assert "NEGATIVE_BALANCE" in {anomaly.code for anomaly in full_check().anomalies}


@pytest.mark.django_db
def test_tra_04_published_digest_must_still_match() -> None:
    coffre = make_coffre()
    entry = donate(coffre, 5_000)
    assert full_check([(entry.seq, entry.hash), (0, "")]).ok
    report = full_check([(entry.seq, "f" * 64)])
    assert [str(anomaly) for anomaly in report.anomalies] == ["DIGEST_MISMATCH (n° 1)"]


@pytest.mark.django_db
def test_b5_verify_until_a_date() -> None:
    coffre = make_coffre()
    donate(coffre, 1_000)
    assert verify_chain(until=timezone.now() - timedelta(days=1)).checked == 0
    assert verify_chain(until=timezone.now() + timedelta(seconds=1)).checked == 1


# Empreinte quotidienne (B11, TRA-04) -----------------------------------------------------------


@pytest.mark.django_db
def test_tra_04_daily_digest_is_published_once() -> None:
    coffre = make_coffre()
    donate(coffre, 1_000)
    last = donate(coffre, 2_000)
    today = niamey_today()
    outcome = publish_daily_digest(today)
    assert outcome.digest is not None and outcome.report is not None and outcome.report.ok
    assert (outcome.digest.last_seq, outcome.digest.last_hash) == (last.seq, last.hash)
    assert outcome.digest.transactions_count == 2
    again = publish_daily_digest(today)
    assert again.already_published and DailyDigest.objects.count() == 1


@pytest.mark.django_db
def test_tra_04_digest_stops_at_midnight_niamey() -> None:
    coffre = make_coffre()
    donate(coffre, 1_000)
    outcome = publish_daily_digest(yesterday())
    assert outcome.digest is not None
    assert (
        outcome.digest.last_seq,
        outcome.digest.last_hash,
        outcome.digest.transactions_count,
    ) == (0, "", 0)
    assert end_of_day(yesterday()).hour == 0


@pytest.mark.django_db
def test_b5_anomaly_alerts_admins_and_publishes_nothing(caplog: pytest.LogCaptureFixture) -> None:
    admin = User.objects.create_superuser(
        "+22790000098", "mot-de-passe-de-test-123", full_name="Admin"
    )
    User.objects.create_user("+22790000097", full_name="Citoyen")
    coffre = make_coffre()
    entry = donate(coffre, 1_000)
    bypass_triggers(
        "UPDATE ledger_transaction SET hash = repeat('1', 64) WHERE id = %s", [str(entry.id)]
    )
    outcome = publish_daily_digest(niamey_today())
    assert outcome.digest is None and outcome.report is not None and not outcome.report.ok
    assert not DailyDigest.objects.exists()
    alert = Notification.objects.get()
    assert alert.user == admin and alert.type == "LEDGER_INTEGRITY"
    assert "HASH_MISMATCH (n° 1)" in alert.body
    assert AuditLog.objects.filter(action="ledger.integrity_failed").count() == 1
    assert any(record.getMessage() == "ledger.integrity.failed" for record in caplog.records)
    publish_daily_digest(niamey_today())
    assert Notification.objects.count() == 1  # Une seule alerte par journée contrôlée.


@pytest.mark.django_db
def test_b11_scheduled_task_and_command() -> None:
    coffre = make_coffre()
    donate(coffre, 1_000)
    result = daily_integrity_check()
    assert result == {
        "date": yesterday().isoformat(),
        "published": True,
        "alreadyPublished": False,
        "anomalies": 0,
    }
    out = StringIO()
    call_command("verify_ledger", stdout=out)
    assert "Registre intact : 1 transaction(s)" in out.getvalue()
    bypass_triggers("UPDATE ledger_transaction SET type = 'MATCHING'")
    with pytest.raises(CommandError, match="anomalie"):
        call_command("verify_ledger", stdout=StringIO(), stderr=StringIO())


# Écritures simultanées (B5 règles 3 à 5, B20) --------------------------------------------------


def run_together(count: int, work: Callable[[int], None]) -> list[BaseException]:
    """Lance `count` écritures en même temps, chacune sur sa propre connexion PostgreSQL."""
    barrier = threading.Barrier(count)
    errors: list[BaseException] = []

    def target(index: int) -> None:
        try:
            barrier.wait(timeout=10)
            work(index)
        except BaseException as error:  # noqa: BLE001 — rapporté au test principal
            errors.append(error)
        finally:
            connection.close()

    threads = [threading.Thread(target=target, args=(index,)) for index in range(count)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=60)
    return errors


@pytest.mark.django_db(transaction=True, serialized_rollback=True)
def test_b5_simultaneous_debits_never_overdraw() -> None:
    coffre = make_coffre("Concurrence")
    donate(coffre, 10_000)
    successes: list[int] = []

    def debit(index: int) -> None:
        with transaction.atomic():
            pay(coffre, 7_000)
        successes.append(index)

    errors = run_together(2, debit)
    assert len(successes) == 1
    assert len(errors) == 1 and isinstance(errors[0], InsufficientFunds)
    assert balance_of(coffre) == 3_000
    assert full_check().ok


@pytest.mark.django_db(transaction=True, serialized_rollback=True)
def test_b5_simultaneous_writers_keep_numbering_without_gaps() -> None:
    coffre = make_coffre("Numérotation")
    writers, per_writer = 6, 5

    def write(index: int) -> None:
        for step in range(per_writer):
            with transaction.atomic():
                donate(coffre, 100 * (index + 1) + step)

    assert run_together(writers, write) == []
    seqs = list(LedgerTransaction.objects.order_by("seq").values_list("seq", flat=True))
    assert seqs == list(range(1, writers * per_writer + 1))
    report = full_check()
    assert report.ok and report.checked == writers * per_writer
