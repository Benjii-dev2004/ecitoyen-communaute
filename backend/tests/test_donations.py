"""A8.3, A8.11, B6, B20 et B22.6 — dons, paiements simulés, reçus, remboursement, transparence."""

import json
import time
from datetime import timedelta
from typing import Any
from unittest.mock import patch
from uuid import uuid4

import pytest
from django.contrib.gis.geos import Point
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from apps.audit.models import AuditLog
from apps.expenses.models import Expense
from apps.geo.models import Commune, Quartier
from apps.ledger.models import LedgerAccount, LedgerTransaction
from apps.ledger.services import (
    Movement,
    balance_of,
    open_account,
    record_transaction,
    system_account,
)
from apps.notifications.models import Notification, SmsMessage
from apps.parameters.models import Setting
from apps.payments import services
from apps.payments.models import Donation, ReconciliationReport, WebhookEvent
from apps.payments.providers import (
    SIGNATURE_HEADER,
    MockPaymentProvider,
    PaymentProviderError,
    mock_fee,
    mock_notification_body,
    sign_mock,
)
from apps.payments.tasks import check_pending_donations, mock_notify, reconcile
from apps.projects.models import Project
from apps.transparency.models import DailyDigest
from apps.users import tokens
from apps.users.models import AuthSession, User
from tests.helpers import login_with_totp

pytestmark = pytest.mark.django_db
JSON = "application/json"


@pytest.fixture(autouse=True)
def _tasks_run_here(eager_celery: None) -> None:
    """Les tâches (SMS) s'exécutent dans le test, jamais dans la vraie file Redis."""


@pytest.fixture(autouse=True)
def instant_mock(settings: Any) -> Any:
    """Simulateur sans délai ; ses notifications sont gardées puis livrées par le test."""
    settings.PAYMENT_MOCK_DELAY_SECONDS = 0
    settings.API_URL = "http://testserver"
    settings.APP_URL = "https://app.test"
    sent: list[tuple[str, str]] = []
    with patch("apps.payments.tasks.mock_notify.apply_async") as schedule:
        schedule.side_effect = lambda args, countdown: sent.append((args[0], args[1]))
        yield sent


def deliver(client: Client, provider_ref: str, *, signature: str | None = None) -> Any:
    """Le simulateur appelle l'adresse de notification, signée comme un vrai agrégateur."""
    body = mock_notification_body(provider_ref)
    return client.post(
        "/api/v1/payments/webhooks/mock",
        data=body,
        content_type=JSON,
        headers={SIGNATURE_HEADER: signature if signature is not None else sign_mock(body)},
    )


def open_quartier(name: str = "Lazaret") -> Quartier:
    quartier = Quartier.objects.create(
        commune=Commune.objects.get(name="Niamey III"),
        name=name,
        slug=name.lower(),
        center=Point(2.075, 13.535, srid=4326),
        state=Quartier.State.OPEN,
    )
    open_account(LedgerAccount.Type.QUARTIER_COFFRE, f"Coffre — {name}", quartier_id=quartier.pk)
    return quartier


def donate(client: Client, quartier: Quartier | None, key: str | None = None, **body: Any) -> Any:
    payload = {"amount": 1000, "method": "AIRTEL_MONEY", "phone": "90 12 34 56", **body}
    if quartier is not None and "projectId" not in body:
        payload["quartierId"] = str(quartier.id)
    return client.post(
        "/api/v1/donations",
        payload,
        content_type=JSON,
        headers={"Idempotency-Key": key or str(uuid4())},
    )


def coffre(quartier: Quartier) -> LedgerAccount:
    return LedgerAccount.objects.get(type="QUARTIER_COFFRE", quartier=quartier)


def code(response: Any) -> str:
    value: str = response.json()["error"]["code"]
    return value


def bearer(user: User) -> dict[str, str]:
    session = AuthSession.objects.create(
        user=user,
        refresh_token_hash=tokens.hash_refresh_token(uuid4().hex),
        expires_at=timezone.now() + timedelta(days=1),
    )
    token = tokens.issue_access_token(user.id, session.id, user.platform_role)
    return {"Authorization": f"Bearer {token}"}


# Parcours complet (CA-DON-01, CA-DON-04) -------------------------------------------------------


def test_ca_don_01_donation_appears_in_public_ledger_within_seconds(
    client: Client, instant_mock: list[tuple[str, str]], django_capture_on_commit_callbacks: Any
) -> None:
    quartier = open_quartier()
    response = donate(client, quartier)
    assert response.status_code == 201
    body = response.json()
    assert (
        body["status"] == "PENDING"
        and body["simulated"]
        and body["instruction"] == "VALIDATE_ON_PHONE"
    )
    assert body["totalCharged"] == 1000 and body["feeAmount"] == 15
    assert instant_mock == [
        (Donation.objects.get().provider_ref, "http://testserver/api/v1/payments/webhooks/mock")
    ]

    started = time.monotonic()
    with django_capture_on_commit_callbacks(execute=True):
        assert deliver(client, instant_mock[0][0]).json() == {"result": "processed"}
    status = client.get(f"/api/v1/donations/{body['id']}").json()
    assert status == {"id": body["id"], "status": "SUCCEEDED", "amount": 1000}
    page = client.get(f"/api/v1/quartiers/{quartier.id}/ledger").json()
    assert time.monotonic() - started < 10
    assert page["balance"] == 1000 - 15
    first, second = page["items"]
    assert (first["type"], first["amount"], first["balanceAfter"]) == ("PAYMENT_FEE", -15, 985)
    assert (second["type"], second["amount"], second["donationRef"]) == (
        "DONATION",
        1000,
        body["shortRef"],
    )
    assert second["donorDisplay"] is None  # Don sans nom : anonyme.

    # CA-DON-04 : reçu SMS avec montant, quartier et référence courte.
    sms = SmsMessage.objects.get(template="donation_receipt")
    assert sms.to_phone == "+22790123456"
    assert "1 000 FCFA" in sms.body and "Lazaret" in sms.body and body["shortRef"] in sms.body
    assert f"https://app.test/recu/{body['shortRef']}" in sms.body and len(sms.body) <= 160
    assert sms.status == SmsMessage.Status.SENT
    assert AuditLog.objects.filter(action="donation.succeeded").count() == 1


def test_don_07_public_receipt_never_shows_the_phone(client: Client, instant_mock: Any) -> None:
    quartier = open_quartier()
    response = donate(client, quartier, donorName="Aïcha Moussa", platformTip=200, coverFees=True)
    deliver(client, instant_mock[0][0])
    short_ref = response.json()["shortRef"]
    receipt = client.get(f"/api/v1/donations/{short_ref.lower()}/receipt")
    assert receipt.status_code == 200
    body = receipt.json()
    assert body["donorDisplay"] == "A*** M***" and body["status"] == "SUCCEEDED"
    assert [entry["type"] for entry in body["ledger"]] == ["DONATION", "PLATFORM_CONTRIBUTION"]
    assert "+227" not in receipt.content.decode() and "90123456" not in receipt.content.decode()
    by_id = client.get(f"/api/v1/donations/{response.json()['id']}/receipt").json()
    assert by_id["shortRef"] == short_ref
    assert client.get("/api/v1/donations/INCONNU1/receipt").status_code == 404


# Unicité et notifications (CA-DON-02, CA-DON-03, RG-DON-02) ------------------------------------


def test_ca_don_03_double_click_creates_a_single_donation(
    client: Client, instant_mock: Any
) -> None:
    quartier = open_quartier()
    key = str(uuid4())
    first = donate(client, quartier, key)
    second = donate(client, quartier, key, amount=5000)
    assert (first.status_code, second.status_code) == (201, 200)
    assert first.json()["id"] == second.json()["id"] and second.json()["amount"] == 1000
    assert Donation.objects.count() == 1 and len(instant_mock) == 1
    missing = client.post(
        "/api/v1/donations", {"amount": 1000, "method": "CARD"}, content_type=JSON
    )
    assert missing.status_code == 422
    invalid = donate(client, quartier, "pas-une-cle")
    assert invalid.status_code == 422
    assert invalid.json()["error"]["details"] == [{"field": "Idempotency-Key", "code": "invalid"}]


def test_ca_don_02_same_confirmation_twice_credits_once(client: Client, instant_mock: Any) -> None:
    quartier = open_quartier()
    donate(client, quartier)
    ref = instant_mock[0][0]
    assert deliver(client, ref).json()["result"] == "processed"
    assert deliver(client, ref).json()["result"] == "duplicate"
    donation = Donation.objects.get()
    # Même une seconde vérification directe ne crédite pas deux fois.
    services.settle_success(donation.pk, 15)
    services.refresh_donation(donation)
    assert LedgerTransaction.objects.filter(type="DONATION").count() == 1
    assert balance_of(coffre(quartier)) == 985
    assert WebhookEvent.objects.count() == 1


def test_rg_don_02_bad_signature_is_ignored(client: Client, instant_mock: Any) -> None:
    quartier = open_quartier()
    donate(client, quartier)
    response = deliver(client, instant_mock[0][0], signature="0" * 64)
    assert response.status_code == 401 and code(response) == "SIGNATURE_INVALID"
    event = WebhookEvent.objects.get()
    assert not event.signature_ok and event.error == "SIGNATURE"
    assert Donation.objects.get().status == Donation.Status.PENDING
    assert not LedgerTransaction.objects.exists()


def test_rg_don_02_credited_only_after_checking_with_the_provider(
    client: Client, instant_mock: Any, settings: Any
) -> None:
    quartier = open_quartier()
    settings.PAYMENT_MOCK_DELAY_SECONDS = 60  # L'agrégateur répond encore « en attente ».
    donate(client, quartier)
    assert deliver(client, instant_mock[0][0]).json()["result"] == "processed"
    assert Donation.objects.get().status == Donation.Status.PENDING
    assert not LedgerTransaction.objects.exists()


def test_b6_failed_payment_and_unknown_or_unreadable_notifications(
    client: Client, instant_mock: Any
) -> None:
    quartier = open_quartier()
    user = User.objects.create_user("+22791234567", full_name="Moussa Diallo")
    response = client.post(
        "/api/v1/donations",
        {"quartierId": str(quartier.id), "amount": 1013, "method": "MOOV_MONEY"},
        content_type=JSON,
        headers={"Idempotency-Key": str(uuid4()), **bearer(user)},
    )
    assert response.status_code == 201
    donation = Donation.objects.get()
    assert donation.donor == user and donation.donor_phone == "+22791234567"
    assert donation.donor_name == "Moussa Diallo"
    deliver(client, instant_mock[0][0])
    donation.refresh_from_db()
    assert donation.status == Donation.Status.FAILED
    assert Notification.objects.get(user=user).type == "DONATION_FAILED"
    assert deliver(client, "MOCK-INCONNU").json()["result"] == "unknown"
    bad = client.post("/api/v1/payments/webhooks/mock", data=b"pas du json", content_type=JSON)
    assert bad.status_code == 400
    assert (
        client.post("/api/v1/payments/webhooks/autre", data=b"{}", content_type=JSON).status_code
        == 404
    )


def test_rg_don_08_pending_donations_are_checked_then_expired(
    client: Client, instant_mock: Any
) -> None:
    quartier = open_quartier()
    donate(client, quartier, amount=1099)  # Le simulateur ne répond jamais.
    donate(client, quartier, amount=2000)  # Notification perdue, mais paiement réussi.
    Donation.objects.update(created_at=timezone.now() - timedelta(minutes=11))
    assert check_pending_donations() == {"checked": 2, "expired": 0}
    statuses = dict(Donation.objects.values_list("amount", "status"))
    assert statuses == {1099: "PENDING", 2000: "SUCCEEDED"}
    Donation.objects.filter(amount=1099).update(created_at=timezone.now() - timedelta(minutes=31))
    assert check_pending_donations()["expired"] == 1
    assert Donation.objects.get(amount=1099).status == Donation.Status.EXPIRED


def test_b6_status_poll_checks_the_provider_as_a_fallback(
    client: Client, instant_mock: Any
) -> None:
    quartier = open_quartier()
    donation_id = donate(client, quartier).json()["id"]
    assert client.get(f"/api/v1/donations/{donation_id}").json()["status"] == "PENDING"
    Donation.objects.update(created_at=timezone.now() - timedelta(seconds=20))
    assert client.get(f"/api/v1/donations/{donation_id}").json()["status"] == "SUCCEEDED"
    assert client.get(f"/api/v1/donations/{uuid4()}").status_code == 404


# Montants, frais et règles (RG-DON-01, 03, 04, 06, 09) -----------------------------------------


def test_rg_don_06_fees_covered_by_the_donor(client: Client, instant_mock: Any) -> None:
    quartier = open_quartier()
    body = donate(client, quartier, coverFees=True, platformTip=200).json()
    # Total majoré : le coffre reçoit au moins 1 000 ; la plateforme reçoit 200.
    assert body["totalCharged"] == 1219 and body["feeAmount"] == 19
    deliver(client, instant_mock[0][0])
    donation = Donation.objects.get()
    assert donation.fee_amount == mock_fee(1219) == 19
    assert balance_of(coffre(quartier)) == 1000
    assert balance_of(system_account("PLATFORM")) == 200
    assert balance_of(system_account("PAYMENT_FEES")) == 19
    assert balance_of(system_account("EXTERNAL_DONORS")) == -1219


def test_rg_don_06_fees_deducted_and_shared_with_the_tip(client: Client, instant_mock: Any) -> None:
    quartier = open_quartier()
    body = donate(client, quartier, amount=10_000, platformTip=500).json()
    assert body["totalCharged"] == 10_500
    deliver(client, instant_mock[0][0])
    fee = mock_fee(10_500)  # 158
    tip_fee = fee * 500 // 10_500
    assert balance_of(coffre(quartier)) == 10_000 - (fee - tip_fee)
    assert balance_of(system_account("PLATFORM")) == 500 - tip_fee
    assert balance_of(system_account("PAYMENT_FEES")) == fee


def test_b6_fee_estimate_route(client: Client) -> None:
    estimate = client.get(
        "/api/v1/payments/fees-estimate", {"amount": 1000, "method": "CARD", "coverFees": "true"}
    ).json()
    assert estimate == {
        "amount": 1000,
        "fee": 16,
        "platformTip": 0,
        "total": 1016,
        "credited": 1000,
    }
    plain = client.get(
        "/api/v1/payments/fees-estimate", {"amount": 2000, "method": "AIRTEL_MONEY"}
    ).json()
    assert (plain["fee"], plain["total"], plain["credited"]) == (30, 2000, 1970)
    assert (
        client.get("/api/v1/payments/fees-estimate", {"amount": 0, "method": "CARD"}).status_code
        == 422
    )


def test_don_04_suggestions_come_from_parameters(client: Client) -> None:
    for key, value in (
        ("donation.suggested_amounts", [300, 3000]),
        ("donation.tip_suggestions", "x"),
    ):
        setting = Setting.objects.get(key=key)
        setting.value = value
        setting.save()  # Le signal vide le cache des paramètres.
    donations = client.get("/api/v1/config/public").json()["donations"]
    assert donations["suggestedAmounts"] == [300, 3000]
    assert donations["tipSuggestions"] == [100, 200, 500]
    assert donations["minAmount"] == 100 and donations["simulated"] is True


def test_rg_don_01_04_rules_are_enforced(client: Client) -> None:
    quartier = open_quartier()
    assert code(donate(client, quartier, amount=99)) == "AMOUNT_OUT_OF_RANGE"
    assert code(donate(client, quartier, amount=1_000_001)) == "AMOUNT_OUT_OF_RANGE"
    assert donate(client, quartier, method="CASH").status_code == 422
    assert code(donate(client, quartier, phone="")) == "VALIDATION_ERROR"
    assert code(donate(client, quartier, phone="12")) == "VALIDATION_ERROR"
    assert code(donate(client, None)) == "VALIDATION_ERROR"
    constitution = Quartier.objects.create(
        commune=Commune.objects.get(name="Niamey I"), name="Neuf", slug="neuf"
    )
    refused = donate(client, constitution)
    assert refused.status_code == 409 and code(refused) == "QUARTIER_NOT_OPEN"
    frozen = open_quartier("Gelé")
    Quartier.objects.filter(pk=frozen.pk).update(is_frozen=True)
    assert donate(client, frozen).status_code == 201  # RG-QRT-05 : dons acceptés.
    assert not Donation.objects.exclude(quartier=frozen).exists()


def test_rg_don_03_project_must_be_fundraising(client: Client, instant_mock: Any) -> None:
    quartier = open_quartier()
    author = User.objects.create_user("+22791111111", full_name="Animateur")
    project = Project.objects.create(
        quartier=quartier, title="Poubelles", slug="poubelles", category="EQUIPEMENT",
        goal_amount=50_000, status=Project.Status.FUNDRAISING, created_by=author,
    )  # fmt: skip
    response = donate(client, None, projectId=str(project.id))
    assert response.status_code == 201 and response.json()["project"]["slug"] == "poubelles"
    deliver(client, instant_mock[0][0])
    project_page = client.get(f"/api/v1/projects/{project.id}/ledger").json()
    assert project_page["balance"] == 1000 - 15
    Project.objects.filter(pk=project.pk).update(status=Project.Status.COMPLETED)
    closed = donate(client, None, projectId=str(project.id))
    assert closed.status_code == 409 and code(closed) == "PROJECT_NOT_FUNDRAISING"
    assert donate(client, None, projectId=str(uuid4())).status_code == 404
    assert client.get(f"/api/v1/projects/{uuid4()}/ledger").status_code == 404


def test_b13_ten_donations_per_hour_per_number(client: Client) -> None:
    quartier = open_quartier()
    statuses = [donate(client, quartier).status_code for _ in range(11)]
    assert statuses[:10] == [201] * 10 and statuses[10] == 429


def test_rg_auth_06_suspended_or_invalid_session(client: Client) -> None:
    quartier = open_quartier()
    user = User.objects.create_user("+22791234560", full_name="Suspendu")
    headers = bearer(user)
    user.status = User.Status.SUSPENDED
    user.save()
    payload = {"quartierId": str(quartier.id), "amount": 1000, "method": "CARD"}
    response = client.post(
        "/api/v1/donations", payload, content_type=JSON,
        headers={"Idempotency-Key": str(uuid4()), **headers},
    )  # fmt: skip
    assert code(response) == "ACCOUNT_SUSPENDED"
    response = client.post(
        "/api/v1/donations", payload, content_type=JSON,
        headers={"Idempotency-Key": str(uuid4()), "Authorization": "Bearer faux"},
    )  # fmt: skip
    assert response.status_code == 401


# Mes dons (DON-08) -----------------------------------------------------------------------------


def test_don_08_my_donations(client: Client, instant_mock: Any) -> None:
    quartier = open_quartier()
    user = User.objects.create_user("+22791234568", full_name="Fatouma")
    client.post(
        "/api/v1/donations",
        {"quartierId": str(quartier.id), "amount": 2000, "method": "CARD"},
        content_type=JSON,
        headers={"Idempotency-Key": str(uuid4()), **bearer(user)},
    )
    donate(client, quartier)  # Don d'un visiteur : pas dans l'historique.
    mine = client.get("/api/v1/me/donations", headers=bearer(user)).json()
    assert [(item["amount"], item["quartier"]["slug"]) for item in mine] == [(2000, "lazaret")]
    assert client.get("/api/v1/me/donations").status_code == 401


# Remboursement (DON-10, RG-DON-10) -------------------------------------------------------------


def test_don_10_refund_writes_a_public_reverse_entry(
    client: Client, instant_mock: Any, django_capture_on_commit_callbacks: Any
) -> None:
    quartier = open_quartier()
    donate(client, quartier, platformTip=100)
    deliver(client, instant_mock[0][0])
    donation = Donation.objects.get()
    admin = User.objects.create_superuser(
        "+22790000098", "mot-de-passe-de-test-123", full_name="Admin"
    )
    with pytest.raises(services.ApiError):
        services.refund(donation.pk, admin.pk, "  ")
    services.refund(donation.pk, admin.pk, "Don en double")
    donation.refresh_from_db()
    assert donation.status == Donation.Status.REFUNDED
    refund_entry = LedgerTransaction.objects.get(type="REFUND")
    assert refund_entry.reason == "Don en double" and refund_entry.created_by == admin
    assert balance_of(coffre(quartier)) == 0 and balance_of(system_account("PLATFORM")) == 0
    sms = SmsMessage.objects.get(template="donation_refund")
    assert donation.short_ref in sms.body and "Don en double" in sms.body
    assert AuditLog.objects.filter(action="donation.refunded").exists()
    with pytest.raises(services.ApiError) as again:
        services.refund(donation.pk, admin.pk, "Encore")
    assert again.value.code == "DONATION_NOT_REFUNDABLE"


def test_don_10_refund_refused_when_the_coffre_was_spent(client: Client, instant_mock: Any) -> None:
    quartier = open_quartier()
    donate(client, quartier, amount=10_000)
    deliver(client, instant_mock[0][0])
    record_transaction(
        type="EXPENSE_PAYOUT",
        description="Achat de pelles",
        movements=[
            Movement(coffre(quartier), -9_000),
            Movement(system_account("EXTERNAL_PAYEES"), 9_000),
        ],
    )
    admin = User.objects.create_superuser(
        "+22790000098", "mot-de-passe-de-test-123", full_name="Admin"
    )
    with pytest.raises(services.ApiError) as refused:
        services.refund(Donation.objects.get().pk, admin.pk, "Erreur")
    assert refused.value.code == "INSUFFICIENT_FUNDS"


@pytest.mark.urls("tests.admin_urls")
def test_don_10_back_office_refund_action(client: Client, instant_mock: Any) -> None:
    quartier = open_quartier()
    donation, _created = services.create_donation(
        services.DonationRequest(
            idempotency_key=uuid4(), quartier_id=quartier.id, project_id=None, amount=1000,
            method="AIRTEL_MONEY", phone="90123456", donor_name="", is_anonymous=True,
            cover_fees=False, platform_tip=0,
        ),
        None,
        "127.0.0.1",
    )  # fmt: skip
    services.refresh_donation(donation)
    admin = User.objects.create_superuser(
        "+22790000098", "mot-de-passe-de-test-123", full_name="Admin"
    )
    login_with_totp(client, admin)
    url = reverse("admin:payments_donation_changelist")
    selected = {"_selected_action": [str(donation.pk)], "action": "refund_donations"}
    form = client.post(url, selected)
    assert form.status_code == 200 and "Motif du remboursement" in form.content.decode()
    client.post(url, {**selected, "apply": "1", "reason": "Fraude constatée"})
    donation.refresh_from_db()
    assert donation.status == Donation.Status.REFUNDED
    # Un membre du staff qui n'est pas administrateur ne rembourse pas.
    moderator = User.objects.create_user(
        "+22790000097", "mot-de-passe-de-test-123", full_name="Modération", is_staff=True
    )
    other = Client()
    login_with_totp(other, moderator)
    response = other.post(url, {**selected, "apply": "1", "reason": "Essai"}, follow=True)
    assert response.status_code in (200, 403)


# Réconciliation (B5, B11) ----------------------------------------------------------------------


def test_b5_daily_reconciliation(client: Client, instant_mock: Any) -> None:
    quartier = open_quartier()
    admin = User.objects.create_superuser(
        "+22790000098", "mot-de-passe-de-test-123", full_name="Admin"
    )
    for amount in (1000, 2500):
        donate(client, quartier, amount=amount, method="MOOV_MONEY")
    for ref, _url in instant_mock:
        deliver(client, ref)
    today = timezone.now().astimezone(services.NIAMEY).date()
    report = services.reconcile(today)
    assert report.status == ReconciliationReport.Status.OK
    assert report.ledger_total == report.provider_total == 3500 and report.difference == 0
    assert services.reconcile(today) == report  # Idempotente.
    # L'agrégateur ne connaît plus un paiement : écart et alerte.
    yesterday = today - timedelta(days=1)
    Donation.objects.update(confirmed_at=timezone.now() - timedelta(days=1))
    mismatch = services.reconcile(yesterday)
    assert mismatch.status == ReconciliationReport.Status.MISMATCH
    assert mismatch.difference == -3500 and len(mismatch.details["onlyInLedger"]) == 2
    alert = Notification.objects.get(user=admin)
    assert alert.type == "RECONCILIATION_MISMATCH"
    with patch("apps.payments.services.reconcile") as task_reconcile:
        task_reconcile.return_value = mismatch
        assert reconcile()["status"] == "MISMATCH"


def test_b6_mock_provider_contract() -> None:
    provider = MockPaymentProvider()
    with pytest.raises(PaymentProviderError):
        provider.check("MOCK-ABSENT")
    with pytest.raises(PaymentProviderError):
        provider.parse_notification({}, b"{}")
    with patch("apps.payments.tasks._post", return_value=200) as post:
        assert mock_notify("MOCK-1", "http://testserver/hook") == "200"
    headers = post.call_args.args[2]
    assert headers[SIGNATURE_HEADER] == sign_mock(post.call_args.args[1])
    with patch("apps.payments.tasks._post", side_effect=OSError):
        assert mock_notify("MOCK-1", "http://testserver/hook") == "unreachable"
    assert json.loads(mock_notification_body("MOCK-1"))["event_id"] == "evt-MOCK-1"


# Transparence (TRA-01 à TRA-04) ----------------------------------------------------------------


def test_tra_01_ledger_pages_with_running_balance(client: Client, instant_mock: Any) -> None:
    quartier = open_quartier()
    for amount in (1000, 2000, 3000):
        donate(client, quartier, amount=amount, coverFees=True, donorName="Ibrahim Sani")
    for ref, _url in instant_mock:
        deliver(client, ref)
    page = client.get(f"/api/v1/quartiers/{quartier.id}/ledger", {"limit": 2}).json()
    assert [item["balanceAfter"] for item in page["items"]] == [6000, 3000]
    assert page["items"][0]["donorDisplay"] == "I*** S***" and page["nextCursor"]
    rest = client.get(
        f"/api/v1/quartiers/{quartier.id}/ledger", {"limit": 2, "cursor": page["nextCursor"]}
    ).json()
    assert [item["balanceAfter"] for item in rest["items"]] == [1000] and rest["nextCursor"] is None
    assert "+227" not in json.dumps(page)
    empty = Quartier.objects.create(
        commune=Commune.objects.get(name="Niamey I"), name="Vide", slug="vide"
    )
    assert client.get(f"/api/v1/quartiers/{empty.id}/ledger").json() == {
        "balance": 0, "items": [], "nextCursor": None,
    }  # fmt: skip
    assert client.get(f"/api/v1/quartiers/{uuid4()}/ledger").status_code == 404
    bad = client.get(f"/api/v1/quartiers/{quartier.id}/ledger", {"cursor": "WyJ4Il0"})
    assert bad.status_code == 422


def test_tra_02_04_summary_and_digests(client: Client, instant_mock: Any) -> None:
    quartier = open_quartier()
    donate(client, quartier, amount=4000, platformTip=100)
    deliver(client, instant_mock[0][0])
    DailyDigest.objects.create(
        date=timezone.now().date(), last_seq=3, last_hash="a" * 64, transactions_count=3
    )
    summary = client.get("/api/v1/transparency/summary").json()
    assert summary["collected"] == 4000 and summary["platformContributions"] > 0
    assert summary["inFunds"] == balance_of(coffre(quartier)) and summary["donationsCount"] == 1
    assert summary["lastDigest"]["lastSeq"] == 3
    digests = client.get("/api/v1/transparency/digests").json()
    assert digests["items"][0]["lastHash"] == "a" * 64 and "SHA-256" in digests["hashFormat"]


def test_tra_03_trust_indicators(client: Client) -> None:
    quartier = open_quartier()
    author = User.objects.create_user("+22791111112", full_name="Trésorier")
    now = timezone.now()
    common = {
        "quartier": quartier,
        "requested_by": author,
        "supplier_name": "Quincaillerie",
        "payout_method": "MOBILE_MONEY",
        "supplier_phone": "+22790000001",
        "purpose": "Pelles",
    }
    Expense.objects.create(
        **common,
        amount=1000,
        status="JUSTIFIED",
        paid_at=now - timedelta(days=6),
        justification_due_at=now - timedelta(days=1),
        justified_at=now - timedelta(days=3),
    )
    Expense.objects.create(
        **common,
        amount=2000,
        status="FLAGGED",
        paid_at=now - timedelta(days=9),
        justification_due_at=now - timedelta(days=2),
        flagged_at=now - timedelta(days=1),
    )
    trust = client.get(f"/api/v1/quartiers/{quartier.id}/trust").json()
    assert trust == {
        "paidExpenses": 2, "justifiedOnTimePercent": 50,
        "averageJustificationDays": 3.0, "flaggedCount": 1,
    }  # fmt: skip
    assert client.get(f"/api/v1/quartiers/{uuid4()}/trust").status_code == 404
