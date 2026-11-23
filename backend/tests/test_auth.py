"""A8.1, B7, B13, B20 et B22.3 — authentification : OTP, sessions, jetons d'action, staff."""

import logging
import time
from base64 import b32encode
from collections.abc import Callable
from datetime import timedelta
from io import StringIO
from typing import Any
from unittest.mock import patch
from uuid import uuid4

import jwt
import pytest
from django.conf import settings
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import Client, override_settings
from django.urls import reverse
from django.utils import timezone
from django_otp.oath import TOTP
from django_otp.plugins.otp_totp.models import TOTPDevice

from apps.audit import services as audit
from apps.audit.models import AuditLog
from apps.core.errors import ApiError
from apps.core.logging import SafeJsonFormatter
from apps.core.tasks import cleanup
from apps.notifications.models import SmsMessage
from apps.notifications.sms import MockSmsProvider, read_outbox
from apps.notifications.sms_texts import CODE_MASK, otp_text
from apps.notifications.tasks import send_otp_sms
from apps.users import services, tokens
from apps.users.models import AuthSession, OtpCode, User
from apps.users.otp import derive_code
from apps.users.phones import InvalidPhone, mask_phone, normalize_phone
from tests.helpers import login_with_totp

pytestmark = pytest.mark.django_db

PHONE = "+22790123456"
JSON = "application/json"
REFRESH = "ecitoyen_refresh"
Capture = Callable[..., Any]


def request_code(client: Client, phone: str = PHONE, **extra: Any) -> Any:
    return client.post("/api/v1/auth/otp/request", {"phone": phone}, content_type=JSON, **extra)


def last_code(phone: str = PHONE, purpose: str = OtpCode.Purpose.LOGIN) -> str:
    return derive_code(OtpCode.objects.filter(phone=phone, purpose=purpose).latest("created_at").id)


def verify(client: Client, code: str, phone: str = PHONE) -> Any:
    return client.post("/api/v1/auth/otp/verify", {"phone": phone, "code": code}, content_type=JSON)


def login(client: Client, phone: str = PHONE) -> str:
    assert request_code(client, phone).status_code == 202
    response = verify(client, last_code(phone), phone)
    assert response.status_code == 200, response.content
    token: str = response.json()["accessToken"]
    return token


def auth(token: str) -> dict[str, Any]:
    return {"HTTP_AUTHORIZATION": f"Bearer {token}"}


def error_code(response: Any) -> str:
    code: str = response.json()["error"]["code"]
    return code


def totp_now(device: TOTPDevice) -> str:
    totp = TOTP(device.bin_key, device.step, device.t0, device.digits, device.drift)
    totp.time = time.time()
    return str(totp.token()).zfill(device.digits)


# Numéros (RG-AUTH-01, AUTH-04) -----------------------------------------------------------------


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("90 12 34 56", "+22790123456"),
        ("+227 90.12.34.56", "+22790123456"),
        ("0022790123456", "+22790123456"),
        ("+33 6 12 34 56 78", "+33612345678"),
        ("+1 (202) 555-0143", "+12025550143"),
    ],
)
def test_rg_auth_01_numbers_are_normalized_to_e164(raw: str, expected: str) -> None:
    assert normalize_phone(raw) == expected


@pytest.mark.parametrize(
    "raw", ["", "1234", "+227 9012345", "+227901234567", "+33 1", "abc", "+999123456789"]
)
def test_rg_auth_01_invalid_numbers_are_refused(raw: str) -> None:
    with pytest.raises(InvalidPhone):
        normalize_phone(raw)


def test_b13_masked_numbers() -> None:
    assert mask_phone("+22790123456") == "+227 ** ** 34 56"
    assert mask_phone("+33612345678") == "+33 ** ** 56 78"


# Inscription et connexion (AUTH-01, AUTH-02, CA-AUTH-01) ---------------------------------------


def test_ca_auth_01_signup_then_profile(
    client: Client, eager_celery: None, django_capture_on_commit_callbacks: Capture
) -> None:
    with django_capture_on_commit_callbacks(execute=True):
        response = request_code(client, "90 12 34 56", HTTP_ACCEPT_LANGUAGE="fr")
    assert response.status_code == 202
    assert response.json() == {"phoneMasked": "+227 ** ** 34 56", "expiresIn": 300}
    sms = SmsMessage.objects.get()
    assert sms.status == SmsMessage.Status.SENT and sms.template == "otp_login"

    response = verify(client, last_code())
    assert response.status_code == 200
    body = response.json()
    assert body["isNewUser"] is True
    assert body["expiresIn"] == 900
    assert body["user"]["isProfileComplete"] is False
    assert body["user"]["phone"] == PHONE
    assert body["user"]["quartier"] is None and body["user"]["badges"] == []
    cookie = response.cookies[REFRESH]
    assert cookie["httponly"] and cookie["samesite"] == "Strict"
    assert cookie["path"] == "/api/v1/auth" and cookie["secure"]
    assert REFRESH not in body and cookie.value not in response.content.decode()

    token = body["accessToken"]
    response = client.patch(
        "/api/v1/me",
        {"fullName": "  Aïcha   Moussa ", "locale": "ha"},
        content_type=JSON,
        **auth(token),
    )
    assert response.status_code == 200
    assert response.json()["fullName"] == "Aïcha Moussa"
    assert response.json()["isProfileComplete"] is True
    assert client.get("/api/v1/me", **auth(token)).json()["locale"] == "ha"

    # Connexion suivante : même compte, pas de création.
    second = Client()
    assert request_code(second).status_code == 202
    again = verify(second, last_code())
    assert again.json()["isNewUser"] is False
    assert User.objects.count() == 1


def test_auth_01_new_account_takes_the_chosen_language(client: Client) -> None:
    client.post("/api/v1/auth/otp/request", {"phone": PHONE, "locale": "dje"}, content_type=JSON)
    assert SmsMessage.objects.get().locale == "dje"
    response = client.post(
        "/api/v1/auth/otp/verify",
        {"phone": PHONE, "code": last_code(), "locale": "dje"},
        content_type=JSON,
    )
    assert response.json()["user"]["locale"] == "dje"
    assert not User.objects.get().has_usable_password()


def test_b10_invalid_inputs_are_refused_without_echo(client: Client) -> None:
    response = request_code(client, "+227 123")
    assert response.status_code == 422
    assert error_code(response) == "VALIDATION_ERROR"
    assert response.json()["error"]["details"] == [{"field": "phone", "code": "phone_invalid"}]
    assert b"123" not in response.content
    response = client.post(
        "/api/v1/auth/otp/verify", {"phone": PHONE, "code": "12ab56"}, content_type=JSON
    )
    assert response.status_code == 422
    assert b"12ab56" not in response.content


# Codes (RG-AUTH-02, RG-AUTH-04, CA-AUTH-02, CA-AUTH-04) ----------------------------------------


def test_rg_auth_04_code_never_stored_nor_sent_through_the_queue(client: Client) -> None:
    request_code(client)
    otp = OtpCode.objects.get()
    code = derive_code(otp.id)
    assert code not in otp.code_hash and len(otp.code_hash) == 64
    sms = SmsMessage.objects.get()
    assert code not in sms.body and CODE_MASK in sms.body
    for locale in ("fr", "ha", "dje"):
        text = otp_text(code, locale)
        assert code in text and len(text) <= 160 and text.isascii()


def test_rg_auth_04_worker_receives_only_identifiers(
    client: Client, django_capture_on_commit_callbacks: Capture
) -> None:
    with (
        patch("apps.notifications.tasks.send_otp_sms.apply_async") as dispatch,
        django_capture_on_commit_callbacks(execute=True),
    ):
        request_code(client)
    args = dispatch.call_args.kwargs["args"]
    assert args == [str(SmsMessage.objects.get().id), str(OtpCode.objects.get().id)]
    assert last_code() not in str(dispatch.call_args)


def test_ca_auth_04_no_code_token_or_number_in_logs(
    client: Client,
    eager_celery: None,
    django_capture_on_commit_callbacks: Capture,
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.DEBUG)
    with django_capture_on_commit_callbacks(execute=True):
        request_code(client)
    code = last_code()
    verify(client, "000000" if code != "000000" else "111111")
    response = verify(client, code)
    token = response.json()["accessToken"]
    client.post("/api/v1/auth/refresh")
    events = [SafeJsonFormatter().format(record) for record in caplog.records]
    assert any('"auth.otp.sent"' in event for event in events)
    assert any('"sms.sent"' in event for event in events)
    secrets_ = (code, token, response.cookies[REFRESH].value, "90123456")
    for record, event in zip(caplog.records, events, strict=True):
        for secret in secrets_:
            assert secret not in event
            assert secret not in record.getMessage()


def test_ca_auth_02_sixth_attempt_refused_even_with_the_right_code(client: Client) -> None:
    request_code(client)
    code = last_code()
    wrong = "000000" if code != "000000" else "111111"
    messages = []
    for _ in range(4):
        response = verify(client, wrong)
        assert error_code(response) == "OTP_INVALID"
        messages.append(response.json()["error"]["message"])
    assert messages[0] == "Code incorrect. Il vous reste 4 essais."
    assert messages[-1] == "Code incorrect. Il vous reste 1 essai."
    assert error_code(verify(client, wrong)) == "OTP_TOO_MANY_ATTEMPTS"
    response = verify(client, code)
    assert response.status_code == 400
    assert error_code(response) == "OTP_TOO_MANY_ATTEMPTS"
    assert OtpCode.objects.get().attempts == 5
    assert not User.objects.exists()


def test_rg_auth_02_expired_used_and_replaced_codes_are_refused(client: Client) -> None:
    request_code(client)
    first = last_code()
    request_code(client)
    second = last_code()
    if first != second:
        assert error_code(verify(client, first)) == "OTP_INVALID"
    OtpCode.objects.filter(phone=PHONE).update(expires_at=timezone.now() - timedelta(seconds=1))
    assert error_code(verify(client, second)) == "OTP_EXPIRED"
    OtpCode.objects.update(expires_at=timezone.now() + timedelta(minutes=5), attempts=0)
    assert verify(client, second).status_code == 200
    assert error_code(verify(Client(), second)) == "OTP_INVALID"


def test_rg_auth_02_unknown_number_has_no_code(client: Client) -> None:
    assert error_code(verify(client, "123456", "+22791000000")) == "OTP_INVALID"


# Limites d'envoi (RG-AUTH-03) ------------------------------------------------------------------


def test_rg_auth_03_three_sms_per_number_per_15_minutes(client: Client) -> None:
    for _ in range(3):
        assert request_code(client).status_code == 202
    response = request_code(client)
    assert response.status_code == 429
    assert error_code(response) == "RATE_LIMITED"
    assert 0 < int(response["Retry-After"]) <= 15 * 60
    assert OtpCode.objects.count() == 3 and SmsMessage.objects.count() == 3
    OtpCode.objects.update(created_at=timezone.now() - timedelta(minutes=16))
    assert request_code(client).status_code == 202


def test_rg_auth_03_ten_requests_per_ip_per_hour(client: Client) -> None:
    for index in range(10):
        response = request_code(client, f"+2279000{index:04d}", REMOTE_ADDR="10.0.0.9")
        assert response.status_code == 202
    response = request_code(client, "+22790009999", REMOTE_ADDR="10.0.0.9")
    assert response.status_code == 429
    assert request_code(client, "+22790009999", REMOTE_ADDR="10.0.0.10").status_code == 202


# Sessions (RG-AUTH-05, CA-AUTH-03) -------------------------------------------------------------


def test_rg_auth_05_refresh_rotates_the_session(client: Client) -> None:
    old_access = login(client)
    first_cookie = client.cookies[REFRESH].value
    response = client.post("/api/v1/auth/refresh")
    assert response.status_code == 200
    assert response.json()["user"]["phone"] == PHONE
    new_cookie = response.cookies[REFRESH].value
    assert new_cookie != first_cookie
    old, new = AuthSession.objects.order_by("created_at")
    assert old.revoked_at is not None and old.replaced_by_id == new.id
    assert new.refresh_token_hash == tokens.hash_refresh_token(new_cookie)
    # Une requête partie avec l'ancien jeton d'accès reste acceptée pendant sa durée de vie.
    assert client.get("/api/v1/me", **auth(old_access)).status_code == 200
    assert client.get("/api/v1/me", **auth(response.json()["accessToken"])).status_code == 200


def test_ca_auth_03_reused_refresh_token_disconnects_every_device(client: Client) -> None:
    login(client)
    stolen = client.cookies[REFRESH].value
    other_device = Client()
    other_access = login(other_device)
    assert client.post("/api/v1/auth/refresh").status_code == 200
    latest = client.cookies[REFRESH].value

    thief = Client()
    thief.cookies[REFRESH] = stolen
    response = thief.post("/api/v1/auth/refresh")
    assert response.status_code == 401
    assert error_code(response) == "SESSION_REVOKED"
    assert response.cookies[REFRESH].value == ""
    assert not AuthSession.objects.filter(revoked_at__isnull=True).exists()

    client.cookies[REFRESH] = latest
    assert error_code(client.post("/api/v1/auth/refresh")) == "NOT_AUTHENTICATED"
    assert client.get("/api/v1/me", **auth(other_access)).status_code == 401


def test_rg_auth_05_logout_closes_this_device_only(client: Client) -> None:
    access = login(client)
    other = Client()
    other_access = login(other)
    response = client.post("/api/v1/auth/logout")
    assert response.status_code == 204
    assert response.cookies[REFRESH].value == ""
    assert client.get("/api/v1/me", **auth(access)).status_code == 401
    assert client.post("/api/v1/auth/refresh").status_code == 401
    assert other.get("/api/v1/me", **auth(other_access)).status_code == 200
    assert Client().post("/api/v1/auth/logout").status_code == 204


def test_rg_auth_05_expired_or_unknown_refresh_token(client: Client) -> None:
    assert error_code(client.post("/api/v1/auth/refresh")) == "NOT_AUTHENTICATED"
    login(client)
    AuthSession.objects.update(expires_at=timezone.now() - timedelta(seconds=1))
    assert client.post("/api/v1/auth/refresh").status_code == 401
    client.cookies[REFRESH] = "inconnu"
    assert client.post("/api/v1/auth/refresh").status_code == 401


def test_b7_access_tokens_are_checked(client: Client) -> None:
    access = login(client)
    user = User.objects.get()
    session = AuthSession.objects.get()
    now = timezone.now()
    expired = jwt.encode(
        {
            "sub": str(user.id),
            "sid": str(session.id),
            "role": "CITIZEN",
            "typ": "access",
            "iss": "ecitoyen",
            "iat": now - timedelta(minutes=30),
            "exp": now - timedelta(minutes=15),
        },
        settings.JWT_SECRET,
        algorithm="HS256",
    )
    forged = jwt.encode(
        {"sub": str(user.id), "typ": "access"}, "un-autre-secret-de-plus-de-32-octets", "HS256"
    )
    action = tokens.issue_action_token(user.id, f"ROLE_CHANGE:{uuid4()}")
    for token in (expired, forged, action, "n-importe-quoi", access + "x"):
        response = client.get("/api/v1/me", **auth(token))
        assert response.status_code == 401
        assert error_code(response) == "NOT_AUTHENTICATED"
    user.status = User.Status.DELETED
    user.save()
    assert client.get("/api/v1/me", **auth(access)).status_code == 401


@pytest.mark.parametrize(
    "method,path",
    [
        ("get", "/api/v1/me"),
        ("patch", "/api/v1/me"),
        ("post", "/api/v1/auth/action-otp/request"),
        ("post", "/api/v1/auth/action-otp/verify"),
    ],
)
def test_b7_connected_routes_refuse_visitors(client: Client, method: str, path: str) -> None:
    response = getattr(client, method)(path, {}, content_type=JSON)
    assert response.status_code == 401
    assert error_code(response) == "NOT_AUTHENTICATED"


# Compte suspendu (RG-AUTH-06) ------------------------------------------------------------------


def test_rg_auth_06_suspended_account_reads_but_never_writes(client: Client) -> None:
    access = login(client)
    User.objects.update(status=User.Status.SUSPENDED, full_name="Compte suspendu")
    assert client.get("/api/v1/me", **auth(access)).json()["status"] == "SUSPENDED"
    response = client.patch("/api/v1/me", {"fullName": "Autre"}, content_type=JSON, **auth(access))
    assert response.status_code == 403
    assert error_code(response) == "ACCOUNT_SUSPENDED"
    assert "suspendu" in response.json()["error"]["message"]
    response = client.post(
        "/api/v1/auth/action-otp/request",
        {"action": "EXPENSE_DECISION", "targetId": str(uuid4())},
        content_type=JSON,
        **auth(access),
    )
    assert error_code(response) == "ACCOUNT_SUSPENDED"
    # Il peut toujours se reconnecter pour consulter.
    assert login(Client())
    assert User.objects.get().full_name == "Compte suspendu"


def test_auth_03_profile_name_is_required(client: Client) -> None:
    access = login(client)
    response = client.patch("/api/v1/me", {"fullName": "   x  "}, content_type=JSON, **auth(access))
    assert response.status_code == 422
    assert response.json()["error"]["details"] == [{"field": "fullName", "code": "too_short"}]
    response = client.patch("/api/v1/me", {"locale": "en"}, content_type=JSON, **auth(access))
    assert response.status_code == 422


# Actions sensibles (RG-AUTH-08) ----------------------------------------------------------------


def test_rg_auth_08_action_token_for_one_action_only(
    client: Client, eager_celery: None, django_capture_on_commit_callbacks: Capture
) -> None:
    access = login(client)
    user = User.objects.get()
    target = uuid4()
    payload = {"action": "EXPENSE_DECISION", "targetId": str(target)}
    with django_capture_on_commit_callbacks(execute=True):
        response = client.post(
            "/api/v1/auth/action-otp/request", payload, content_type=JSON, **auth(access)
        )
    assert response.status_code == 202
    sms = SmsMessage.objects.get(template="otp_action")
    assert sms.status == SmsMessage.Status.SENT and "depense" in sms.body
    code = last_code(purpose=OtpCode.Purpose.SENSITIVE_ACTION)

    # Un code de connexion ne vaut pas confirmation d'une action, et inversement.
    assert verify(Client(), code).status_code == 400
    response = client.post(
        "/api/v1/auth/action-otp/verify",
        {**payload, "targetId": str(uuid4()), "code": code},
        content_type=JSON,
        **auth(access),
    )
    assert error_code(response) == "OTP_INVALID"
    response = client.post(
        "/api/v1/auth/action-otp/verify",
        {**payload, "code": code},
        content_type=JSON,
        **auth(access),
    )
    assert response.status_code == 200
    assert response.json()["expiresIn"] == 300
    action_token = response.json()["actionToken"]

    other = User.objects.create_user("+22791111111", full_name="Autre personne")
    with pytest.raises(ApiError) as other_user:
        services.require_action_token(other, "EXPENSE_DECISION", target, action_token)
    assert other_user.value.code == "ACTION_TOKEN_INVALID" and other_user.value.status == 403
    with pytest.raises(ApiError):
        services.require_action_token(user, "ROLE_CHANGE", target, action_token)
    services.require_action_token(user, "EXPENSE_DECISION", target, action_token)
    with pytest.raises(ApiError) as reused:
        services.require_action_token(user, "EXPENSE_DECISION", target, action_token)
    assert reused.value.code == "ACTION_TOKEN_INVALID"


def test_rg_auth_08_unknown_action_is_refused(client: Client) -> None:
    access = login(client)
    response = client.post(
        "/api/v1/auth/action-otp/request",
        {"action": "DELETE_EVERYTHING", "targetId": str(uuid4())},
        content_type=JSON,
        **auth(access),
    )
    assert response.status_code == 422
    with pytest.raises(ApiError) as unknown:
        services.verify_action_code(User.objects.get(), "DELETE_EVERYTHING", uuid4(), "123456")
    assert unknown.value.code == "VALIDATION_ERROR"


def test_rg_auth_08_action_token_expires_after_5_minutes() -> None:
    user_id = uuid4()
    token = tokens.issue_action_token(user_id, "ROLE_CHANGE:x")
    with patch(
        "apps.users.tokens.timezone.now", return_value=timezone.now() - timedelta(minutes=6)
    ):
        old = tokens.issue_action_token(user_id, "ROLE_CHANGE:x")
    with pytest.raises(tokens.InvalidToken):
        tokens.consume_action_token(old, user_id, "ROLE_CHANGE:x")
    tokens.consume_action_token(token, user_id, "ROLE_CHANGE:x")


# Envoi des SMS (B4.13, B11) --------------------------------------------------------------------


def test_b4_sms_task_is_idempotent_and_refuses_stale_codes(client: Client) -> None:
    request_code(client)
    sms, otp = SmsMessage.objects.get(), OtpCode.objects.get()
    assert send_otp_sms.apply(args=[str(sms.id), str(otp.id)]).get() == "sent"
    assert send_otp_sms.apply(args=[str(sms.id), str(otp.id)]).get() == "skipped"
    assert send_otp_sms.apply(args=[str(uuid4()), str(otp.id)]).get() == "skipped"
    request_code(client)
    late_sms = SmsMessage.objects.exclude(pk=sms.pk).get()
    late_otp = OtpCode.objects.exclude(pk=otp.pk).get()
    OtpCode.objects.filter(pk=late_otp.pk).update(expires_at=timezone.now())
    assert send_otp_sms.apply(args=[str(late_sms.id), str(late_otp.id)]).get() == "expired"
    late_sms.refresh_from_db()
    assert late_sms.status == SmsMessage.Status.FAILED and late_sms.error == "OTP_EXPIRED"


def test_b4_sms_provider_failure_is_recorded_without_the_text(client: Client) -> None:
    request_code(client)
    sms, otp = SmsMessage.objects.get(), OtpCode.objects.get()
    with patch.object(MockSmsProvider, "send", side_effect=RuntimeError("réseau")):
        result = send_otp_sms.apply(args=[str(sms.id), str(otp.id)], retries=2)
    assert result.get() == "failed"
    sms.refresh_from_db()
    assert sms.status == SmsMessage.Status.FAILED and sms.error == "PROVIDER_ERROR"


def test_dev_sms_outbox_only_in_development(client: Client) -> None:
    assert client.get("/api/v1/dev/sms-outbox").status_code == 404
    assert client.get("/api/v1/config/public").json()["simulatedSms"] is False
    with override_settings(DEBUG=True):
        request_code(client)
        MockSmsProvider().send(PHONE, otp_text(last_code(), "fr"))
        response = client.get("/api/v1/dev/sms-outbox")
        assert response.status_code == 200
        assert response.json()[0]["toMasked"] == "+227 ** ** 34 56"
        assert last_code() in response.json()[0]["body"]
        assert PHONE not in response.content.decode()
        assert client.get("/api/v1/config/public").json()["simulatedSms"] is True
    assert read_outbox() == []


def test_b11_cleanup_removes_only_expired_data(client: Client) -> None:
    login(client)
    request_code(client)
    now = timezone.now()
    OtpCode.objects.filter(consumed_at__isnull=False).update(expires_at=now - timedelta(hours=2))
    SmsMessage.objects.filter(template="otp_login").update(created_at=now - timedelta(days=91))
    old_session = AuthSession.objects.get()
    login(Client(), "+22791111111")
    AuthSession.objects.filter(pk=old_session.pk).update(expires_at=now - timedelta(seconds=1))
    assert cleanup() == {"otp": 1, "sessions": 1, "sms": 2, "media": 0}
    assert OtpCode.objects.count() == 2 and AuthSession.objects.count() == 1
    assert cleanup() == {"otp": 0, "sessions": 0, "sms": 0, "media": 0}


# Back-office du staff (AUTH-08, RG-ROL-06, B17) ------------------------------------------------


@pytest.fixture
def staff() -> User:
    return User.objects.create_superuser(
        phone="+22790000099", full_name="Équipe eCitoyen", password="mot-de-passe-de-test-123"
    )


def staff_login(client: Client, token: str) -> Any:
    return client.post(
        reverse("admin:login"),
        {"username": "+22790000099", "password": "mot-de-passe-de-test-123", "otp_token": token},
    )


@pytest.mark.urls("tests.admin_urls")
def test_auth_08_back_office_requires_password_and_totp(client: Client, staff: User) -> None:
    assert client.get(reverse("admin:index")).status_code == 302
    response = staff_login(client, "123456")
    assert response.status_code == 200
    assert "Aucune application" in response.content.decode()

    device = TOTPDevice.objects.create(user=staff, name="Téléphone", confirmed=True)
    response = staff_login(client, "")
    assert "Saisissez le code" in response.content.decode()
    wrong = "000000" if totp_now(device) != "000000" else "111111"
    assert "Code incorrect" in staff_login(client, wrong).content.decode()
    assert client.get(reverse("admin:index")).status_code == 302

    device.throttle_reset()
    response = staff_login(client, totp_now(device))
    assert response.status_code == 302
    assert client.get(reverse("admin:index")).status_code == 200
    entry = AuditLog.objects.get(action="staff.login")
    assert entry.actor_id == staff.id and entry.after == {"twoFactor": True}
    assert audit.verify_chain()


@pytest.mark.urls("tests.admin_urls")
def test_auth_08_password_session_without_totp_is_refused(client: Client, staff: User) -> None:
    client.force_login(staff)
    assert client.get(reverse("admin:index")).status_code == 302
    citizen = User.objects.create_user("+22791111111", full_name="Citoyen")
    other = Client()
    login_with_totp(other, citizen)
    assert other.get(reverse("admin:index")).status_code == 302
    assert settings.SESSION_COOKIE_AGE == 7200 and settings.SESSION_SAVE_EVERY_REQUEST


@pytest.mark.urls("tests.admin_urls")
def test_auth_08_totp_secret_never_shown_in_back_office(client: Client, staff: User) -> None:
    device = login_with_totp(client, staff)
    for url in (
        reverse("admin:otp_totp_totpdevice_changelist"),
        reverse("admin:otp_totp_totpdevice_change", args=[device.pk]),
    ):
        response = client.get(url)
        assert response.status_code == 200
        page = response.content.decode()
        assert device.key not in page and b32encode(device.bin_key).decode() not in page
    assert client.get(reverse("admin:otp_totp_totpdevice_add")).status_code == 403


def test_auth_08_setup_totp_command(staff: User) -> None:
    def answer_with_current_code(prompt: str) -> str:
        return totp_now(TOTPDevice.objects.get(user=staff))

    out = StringIO()
    with patch("builtins.input", side_effect=answer_with_current_code):
        call_command("setup_totp", phone="+227 90 00 00 99", stdout=out)
    assert "Double authentification activée" in out.getvalue()
    assert TOTPDevice.objects.get(user=staff).confirmed

    with pytest.raises(CommandError, match="déjà associée"):
        call_command("setup_totp", phone="+22790000099", stdout=StringIO())
    with patch("builtins.input", return_value="000000"), pytest.raises(CommandError):
        call_command("setup_totp", phone="+22790000099", reset=True, stdout=StringIO())
    assert not TOTPDevice.objects.filter(user=staff).exists()
    User.objects.create_user("+22791111111", full_name="Citoyen")
    for phone in ("+22791111111", "pas-un-numéro"):
        with pytest.raises(CommandError):
            call_command("setup_totp", phone=phone, stdout=StringIO())


def test_b17_audit_chain_detects_tampering(staff: User) -> None:
    audit.record("test.one", "users.User", str(staff.id), actor_id=staff.id, after={"a": 1})
    audit.record("test.two", "users.User", str(staff.id))
    assert audit.verify_chain()
    last = AuditLog.objects.order_by("-id").first()
    assert last is not None
    AuditLog.objects.create(
        action="test.forged", entity_type="x", entity_id="1", prev_hash=last.hash, hash="0" * 64
    )
    assert not audit.verify_chain()


def test_b7_token_survives_a_small_clock_step_but_still_expires() -> None:
    """Horloge qui recule (WSL, serveurs décalés) : le jeton reste valable, l'expiration aussi."""
    user_id, session_id = uuid4(), uuid4()
    ahead = timezone.now() + timedelta(seconds=3)
    with patch("apps.users.tokens.timezone.now", return_value=ahead):
        token = tokens.issue_access_token(user_id, session_id, "CITIZEN")
    assert tokens.read_access_token(token).user_id == user_id
    past = timezone.now() - tokens.ACCESS_TTL - timedelta(seconds=5)
    with patch("apps.users.tokens.timezone.now", return_value=past):
        expired = tokens.issue_access_token(user_id, session_id, "CITIZEN")
    with pytest.raises(tokens.InvalidToken):
        tokens.read_access_token(expired)
