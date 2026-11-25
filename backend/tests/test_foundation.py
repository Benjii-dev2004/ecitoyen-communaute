"""B10, B13, B15, B17, B20 et B22.1 — contrat du socle, erreurs et droits."""

import json
import logging
from types import SimpleNamespace
from unittest.mock import Mock, patch
from uuid import UUID

import pytest
from django.core.exceptions import PermissionDenied
from django.core.exceptions import ValidationError as ModelValidationError
from django.http import HttpResponse
from django.test import Client, RequestFactory, override_settings
from ninja.errors import HttpError, ValidationError

from apps.core import services
from apps.core.errors import csrf_failure, not_found, server_error
from apps.core.logging import SafeJsonFormatter
from apps.core.tasks import ping
from apps.users.models import User
from config.api import (
    api,
    docs_access,
    http_error,
    permission_error,
    unexpected_error,
    validation_error,
)


@pytest.mark.django_db
def test_b10_public_contract_has_no_personal_data(client: Client) -> None:
    response = client.get("/api/v1/config/public")
    assert response.status_code == 200
    assert response.json() == {
        "appName": "eCitoyen Niger",
        "defaultLocale": "fr",
        "supportedLocales": ["fr", "ha", "dje"],
        "currency": "XOF",
        "simulatedSms": False,
        "donations": {
            "minAmount": 100,
            "maxAmount": 1_000_000,
            "suggestedAmounts": [500, 1000, 2000, 5000],
            "tipSuggestions": [100, 200, 500],
            "simulated": True,
        },
        "voteThreshold": 100_000,
    }


def test_b17_liveness_without_dependencies(client: Client) -> None:
    response = client.get("/api/v1/health/live", HTTP_X_REQUEST_ID="invalid-token")
    assert response.status_code == 200
    UUID(response["X-Request-ID"])
    request_id = "00000000-0000-4000-8000-000000000001"
    assert (
        client.get("/api/v1/health/live", HTTP_X_REQUEST_ID=request_id)["X-Request-ID"]
        == request_id
    )


@pytest.mark.parametrize("ready,status", [(True, 200), (False, 503)])
def test_b17_readiness_contract(client: Client, ready: bool, status: int) -> None:
    with patch("apps.core.services.is_ready", return_value=ready):
        response = client.get("/api/v1/health/ready")
    assert response.status_code == status
    if not ready:
        assert response.json()["error"]["code"] == "SERVICE_UNAVAILABLE"
        assert response.json()["error"]["details"] == []


@pytest.mark.parametrize(
    "failed", [None, "check_database", "check_redis", "check_storage", "check_worker"]
)
def test_b17_one_failed_dependency_prevents_readiness(failed: str | None) -> None:
    with patch.multiple(
        services,
        check_database=Mock(),
        check_redis=Mock(),
        check_storage=Mock(),
        check_worker=Mock(),
    ):
        if failed:
            getattr(services, failed).side_effect = RuntimeError("private connection credentials")
        assert services.is_ready() is (failed is None)


def test_b17_probe_adapters() -> None:
    with (
        patch("apps.core.services.connection") as connection,
        patch("apps.core.services.Redis") as redis,
        patch("apps.core.services.boto3.client") as storage,
        patch("apps.core.services.app.control.ping") as worker,
    ):
        services.check_database()
        connection.cursor.return_value.__enter__.return_value.execute.assert_called_once_with(
            "SELECT 1"
        )
        services.check_redis()
        redis.from_url.return_value.__enter__.return_value.ping.assert_called_once()
        services.check_storage()
        assert storage.return_value.head_bucket.call_count == 2
        worker.return_value = [{"worker": {"ok": "pong"}}]
        services.check_worker()
        worker.return_value = []
        with pytest.raises(RuntimeError):
            services.check_worker()
    assert ping() == "pong"


@override_settings(DEBUG=False, SECURE_SSL_REDIRECT=False)
def test_b13_openapi_denies_anonymous_in_production(client: Client) -> None:
    for route in ("/api/v1/docs", "/api/v1/openapi.json"):
        response = client.get(route)
        assert response.status_code == 403
        assert response.json()["error"]["code"] == "FORBIDDEN"


@override_settings(DEBUG=True)
def test_b10_openapi_available_in_local(client: Client) -> None:
    assert client.get("/api/v1/openapi.json").status_code == 200
    assert client.get("/api/v1/docs").status_code == 200


@override_settings(DEBUG=False)
@pytest.mark.parametrize(
    "staff,active,expected", [(True, True, 200), (False, True, 403), (True, False, 403)]
)
def test_b13_documentation_staff_guard(staff: bool, active: bool, expected: int) -> None:
    request = RequestFactory().get("/api/v1/docs")
    request.user = SimpleNamespace(is_authenticated=True, is_staff=staff, is_active=active)  # type: ignore[assignment]
    assert docs_access(lambda *_args, **_kwargs: HttpResponse())(request).status_code == expected


def test_b10_errors_never_echo_inputs() -> None:
    request = RequestFactory().get("/")
    secret = "+22790123456 token-secret 123456"
    exc = ValidationError(
        [{"loc": ("body", "phone"), "type": "string_type", "msg": secret, "input": secret}]
    )
    responses = [
        validation_error(request, exc),
        http_error(request, HttpError(403, secret)),
        permission_error(request, PermissionDenied(secret)),
        unexpected_error(request, RuntimeError(secret)),
        csrf_failure(request, secret),
        not_found(request),
        server_error(request),
    ]
    for response in responses:
        payload = json.loads(response.content)
        assert set(payload["error"]) == {"code", "message", "details"}
        assert secret.encode() not in response.content
    assert json.loads(responses[0].content)["error"]["details"] == [
        {"field": "body.phone", "code": "string_type"}
    ]


def test_b13_logs_discard_sensitive_free_text() -> None:
    record = logging.LogRecord(
        "test", logging.ERROR, "", 1, "OTP +22790123456 %s", ("token-secret",), None
    )
    record.request_id = "token-secret"
    result = SafeJsonFormatter().format(record)
    assert all(secret not in result for secret in ("22790123456", "token-secret", "OTP"))
    record.msg = "request.completed"
    record.request_id = "00000000-0000-4000-8000-000000000001"
    record.status = 200
    assert json.loads(SafeJsonFormatter().format(record))["status"] == 200


def test_b10_all_foundation_routes_have_named_operations() -> None:
    schema = api.get_openapi_schema()
    assert {
        operation["operationId"] for path in schema["paths"].values() for operation in path.values()
    } == {
        "getPublicConfig",
        "getLiveness",
        "getReadiness",
        "requestOtp",
        "verifyOtp",
        "refreshSession",
        "logout",
        "requestActionOtp",
        "verifyActionOtp",
        "getMe",
        "updateMe",
        "getDevSmsOutbox",
        "listRegions",
        "listCommunes",
        "listQuartiers",
        "locateQuartier",
        "getQuartiersMap",
        "getQuartier",
        "getQuartierTeam",
        "joinQuartier",
        "verifyResidenceByGps",
        "vouchNeighbour",
        "followQuartier",
        "unfollowQuartier",
        "createDonation",
        "getDonationStatus",
        "getDonationReceipt",
        "estimateFees",
        "receivePaymentWebhook",
        "listMyDonations",
        "getQuartierLedger",
        "getProjectLedger",
        "getTransparencySummary",
        "listDailyDigests",
        "getQuartierTrust",
        "requestMediaUpload",
        "confirmMediaUpload",
        "getMedia",
        "listQuartierProjects",
        "getProject",
        "createProject",
        "updateProject",
        "submitProject",
        "startProject",
        "completeProject",
        "cancelProject",
        "requestAllocation",
        "decideAllocation",
        "listQuartierEvents",
        "getEvent",
        "createEvent",
        "updateEvent",
        "cancelEvent",
        "registerToEvent",
        "unregisterFromEvent",
        "getEventCheckinCode",
        "checkInToEvent",
        "closeEvent",
        "listMyEvents",
        "getReviewQueue",
        "claimReview",
        "submitReview",
        "listReports",
        "getReport",
        "createReport",
        "confirmReport",
        "resolveReport",
        "listMyReports",
        "listEventReports",
        "setEventReports",
    }


@pytest.mark.django_db
def test_b4_initial_custom_user_never_assigns_citizen_password() -> None:
    user = User.objects.create_user("+22790000001", password="unused", full_name="Compte fictif")
    assert isinstance(user.pk, UUID)
    assert not user.has_usable_password()
    assert user.is_active
    user.status = User.Status.SUSPENDED
    assert not user.is_active
    assert str(user) == "Compte fictif"
    with pytest.raises(ModelValidationError):
        User.objects.create_user("bad-phone", full_name="Compte fictif")


@pytest.mark.django_db
def test_b4_admin_bootstrap_requires_staff_and_password() -> None:
    with pytest.raises(ValueError):
        User.objects.create_superuser("+22790000002", full_name="Compte fictif")
    user = User.objects.create_superuser(
        "+22790000002", "test-only-not-a-real-secret", full_name="Compte fictif"
    )
    assert user.is_staff and user.is_superuser and user.platform_role == "ADMIN"
    assert user.check_password("test-only-not-a-real-secret")


@pytest.mark.parametrize(
    "method,path,status", [("get", "/api/v1/unknown", 404), ("post", "/api/v1/config/public", 405)]
)
def test_b10_routing_errors_use_json_envelope(
    client: Client, method: str, path: str, status: int
) -> None:
    response = getattr(client, method)(path)
    assert response.status_code == status
    assert "error" in response.json()
