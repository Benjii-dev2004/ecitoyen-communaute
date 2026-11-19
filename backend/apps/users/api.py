"""Routes AUTH et Moi (B10). Fines : validation, droits, appel du service, réponse."""

from django.conf import settings
from django.http import HttpRequest, HttpResponse, JsonResponse
from ninja import Router, Status

from apps.core.errors import ApiError, api_error_response
from apps.core.ratelimit import client_ip
from apps.core.schemas import ErrorResponse
from apps.users import services
from apps.users.auth import bearer, current_user
from apps.users.schemas import (
    ActionOtpRequestIn,
    ActionOtpVerifyIn,
    ActionTokenOut,
    CodeSentOut,
    LoginOut,
    MeOut,
    MeUpdateIn,
    OtpRequestIn,
    OtpVerifyIn,
    SessionOut,
)
from apps.users.tokens import REFRESH_TTL

router = Router(tags=["Authentification"])
me_router = Router(tags=["Moi"])

# PWA : le jeton de rafraîchissement ne quitte jamais le cookie (B7, DEC-049).
REFRESH_COOKIE = "ecitoyen_refresh"
REFRESH_COOKIE_PATH = "/api/v1/auth"


def _user_agent(request: HttpRequest) -> str:
    return request.headers.get("User-Agent", "")


def _set_refresh_cookie(response: HttpResponse, token: str) -> None:
    response.set_cookie(
        REFRESH_COOKIE,
        token,
        max_age=int(REFRESH_TTL.total_seconds()),
        path=REFRESH_COOKIE_PATH,
        # HTTPS obligatoire hors développement (aperçu sur téléphone en HTTP local).
        secure=not settings.DEBUG,
        httponly=True,
        samesite="Strict",
    )


def _clear_refresh_cookie(response: HttpResponse) -> None:
    response.delete_cookie(REFRESH_COOKIE, path=REFRESH_COOKIE_PATH, samesite="Strict")


def _session_out(session: services.SessionTokens) -> SessionOut:
    return SessionOut(
        access_token=session.access_token,
        expires_in=session.expires_in,
        user=MeOut.from_profile(services.profile_of(session.user)),
    )


@router.post(
    "/auth/otp/request",
    response={202: CodeSentOut, 422: ErrorResponse, 429: ErrorResponse},
    by_alias=True,
    auth=None,
    operation_id="requestOtp",
)
def request_otp(request: HttpRequest, payload: OtpRequestIn) -> Status[CodeSentOut]:
    """AUTH-01/02, RG-AUTH-03 — envoie un code par SMS (numéro inscrit ou non)."""
    sent = services.request_login_code(payload.phone, client_ip(request.META), payload.locale)
    return Status(202, CodeSentOut(phone_masked=sent.phone_masked, expires_in=sent.expires_in))


@router.post(
    "/auth/otp/verify",
    response={200: LoginOut, 400: ErrorResponse, 422: ErrorResponse},
    by_alias=True,
    auth=None,
    operation_id="verifyOtp",
)
def verify_otp(request: HttpRequest, response: HttpResponse, payload: OtpVerifyIn) -> LoginOut:
    """RG-AUTH-02 et B7 — vérifie le code, crée le compte si besoin, ouvre la session."""
    login = services.verify_login_code(
        payload.phone, payload.code, client_ip(request.META), _user_agent(request), payload.locale
    )
    _set_refresh_cookie(response, login.tokens.refresh_token)
    session = _session_out(login.tokens)
    return LoginOut(**session.model_dump(), is_new_user=login.is_new_user)


@router.post(
    "/auth/refresh",
    response={200: SessionOut, 401: ErrorResponse},
    by_alias=True,
    auth=None,
    operation_id="refreshSession",
)
def refresh(request: HttpRequest, response: HttpResponse) -> SessionOut | JsonResponse:
    """RG-AUTH-05 — remplace la session ; un jeton déjà utilisé déconnecte tous les appareils."""
    try:
        session = services.rotate_session(
            request.COOKIES.get(REFRESH_COOKIE, ""), client_ip(request.META), _user_agent(request)
        )
    except ApiError as exc:
        error = api_error_response(exc)
        _clear_refresh_cookie(error)
        return error
    _set_refresh_cookie(response, session.refresh_token)
    return _session_out(session)


@router.post("/auth/logout", response={204: None}, auth=None, operation_id="logout")
def logout(request: HttpRequest, response: HttpResponse) -> Status[None]:
    """Ferme la session de cet appareil ; sans effet si elle l'est déjà."""
    services.close_session(request.COOKIES.get(REFRESH_COOKIE, ""))
    _clear_refresh_cookie(response)
    return Status(204, None)


@router.post(
    "/auth/action-otp/request",
    response={202: CodeSentOut, 401: ErrorResponse, 403: ErrorResponse, 429: ErrorResponse},
    by_alias=True,
    auth=bearer,
    operation_id="requestActionOtp",
)
def request_action_otp(request: HttpRequest, payload: ActionOtpRequestIn) -> Status[CodeSentOut]:
    """RG-AUTH-08 — code de confirmation lié à une action précise."""
    sent = services.request_action_code(
        current_user(request), payload.action, payload.target_id, client_ip(request.META)
    )
    return Status(202, CodeSentOut(phone_masked=sent.phone_masked, expires_in=sent.expires_in))


@router.post(
    "/auth/action-otp/verify",
    response={200: ActionTokenOut, 400: ErrorResponse, 401: ErrorResponse, 403: ErrorResponse},
    by_alias=True,
    auth=bearer,
    operation_id="verifyActionOtp",
)
def verify_action_otp(request: HttpRequest, payload: ActionOtpVerifyIn) -> ActionTokenOut:
    """B7 — jeton d'action valable 5 minutes, pour cette seule action."""
    token, expires_in = services.verify_action_code(
        current_user(request), payload.action, payload.target_id, payload.code
    )
    return ActionTokenOut(action_token=token, expires_in=expires_in)


@me_router.get(
    "/me",
    response={200: MeOut, 401: ErrorResponse},
    by_alias=True,
    auth=bearer,
    operation_id="getMe",
)
def get_me(request: HttpRequest) -> MeOut:
    """AUTH-03 — mon profil (le numéro n'est renvoyé qu'à son titulaire)."""
    return MeOut.from_profile(services.profile_of(current_user(request)))


@me_router.patch(
    "/me",
    response={200: MeOut, 401: ErrorResponse, 403: ErrorResponse, 422: ErrorResponse},
    by_alias=True,
    auth=bearer,
    operation_id="updateMe",
)
def update_me(request: HttpRequest, payload: MeUpdateIn) -> MeOut:
    """AUTH-03 — nom et langue ; refusé à un compte suspendu (RG-AUTH-06)."""
    user = services.update_profile(
        current_user(request), full_name=payload.full_name, locale=payload.locale
    )
    return MeOut.from_profile(services.profile_of(user))
