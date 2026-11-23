"""Routes des séances et des revues (B10). La logique est dans `services` ; ici, validation et
droits. Le code du QR n'est jamais journalisé (B13)."""

from uuid import UUID

from django.http import HttpRequest
from ninja import Query, Router, Status
from pydantic import Field

from apps.core.schemas import ApiSchema, ErrorResponse
from apps.events import services
from apps.events.schemas import (
    CheckinCodeOut,
    CheckinIn,
    ClaimOut,
    CloseIn,
    EventIn,
    EventOut,
    EventPageOut,
    EventPatchIn,
    EventSummaryOut,
    MyEventOut,
    ParticipationOut,
    ReviewIn,
    ReviewQueueOut,
)
from apps.geo import services as geo
from apps.users.auth import bearer, current_user, optional_user

router = Router(tags=["Séances"])
reviews_router = Router(tags=["Revues"])
PAGE_DEFAULT, PAGE_MAX = 20, 100


class EventPageQuery(ApiSchema):
    when: str | None = Field(None, pattern="^(upcoming|past)$")
    cursor: str | None = None
    limit: int = Field(PAGE_DEFAULT, ge=1, le=PAGE_MAX)


def _detail(event_id: UUID, request: HttpRequest) -> EventOut:
    return EventOut.build(services.by_id(event_id), optional_user(request))


@router.get(
    "/quartiers/{quartier_id}/events",
    response={200: EventPageOut, 404: ErrorResponse, 422: ErrorResponse},
    by_alias=True,
    auth=None,
    operation_id="listQuartierEvents",
)  # fmt: skip
def list_events(
    request: HttpRequest, quartier_id: UUID, query: Query[EventPageQuery]
) -> EventPageOut:
    """QRT-06 — séances d'un quartier : à venir, passées, ou toutes."""
    geo.get_visible(quartier_id)
    offset = int(query.cursor) if query.cursor and query.cursor.isdigit() else 0
    page = list(services.of_quartier(quartier_id, query.when)[offset : offset + query.limit + 1])
    more = len(page) > query.limit
    return EventPageOut(
        items=[EventSummaryOut.of(event) for event in page[: query.limit]],
        next_cursor=str(offset + query.limit) if more else None,
    )


@router.get(
    "/events/{event_id}",
    response={200: EventOut, 401: ErrorResponse, 404: ErrorResponse},
    by_alias=True,
    auth=None,
    operation_id="getEvent",
)  # fmt: skip
def get_event(request: HttpRequest, event_id: UUID) -> EventOut:
    """Page séance : lieu, nombre de présents, photos, ma participation et actions permises."""
    return _detail(event_id, request)


@router.post(
    "/events",
    response={201: EventOut, 401: ErrorResponse, 403: ErrorResponse, 422: ErrorResponse},
    by_alias=True,
    auth=bearer,
    operation_id="createEvent",
)  # fmt: skip
def create_event(request: HttpRequest, payload: EventIn) -> Status[EventOut]:
    """SEA-01 — un animateur crée une séance dans son quartier ; ses membres sont prévenus."""
    event = services.create(current_user(request), payload.to_input())
    return Status(201, _detail(event.pk, request))


@router.patch(
    "/events/{event_id}",
    response={200: EventOut, 401: ErrorResponse, 403: ErrorResponse, 404: ErrorResponse,
              409: ErrorResponse, 422: ErrorResponse},
    by_alias=True,
    auth=bearer,
    operation_id="updateEvent",
)  # fmt: skip
def update_event(request: HttpRequest, event_id: UUID, payload: EventPatchIn) -> EventOut:
    """Modifier une séance prévue ; un changement d'horaire est annoncé aux inscrits."""
    services.update(current_user(request), event_id, payload.to_input())
    return _detail(event_id, request)


@router.post(
    "/events/{event_id}/cancel",
    response={200: EventOut, 401: ErrorResponse, 403: ErrorResponse, 404: ErrorResponse,
              409: ErrorResponse},
    by_alias=True,
    auth=bearer,
    operation_id="cancelEvent",
)  # fmt: skip
def cancel_event(request: HttpRequest, event_id: UUID) -> EventOut:
    """Annuler une séance prévue ; les inscrits sont prévenus."""
    services.cancel(current_user(request), event_id)
    return _detail(event_id, request)


@router.post(
    "/events/{event_id}/registration",
    response={200: ParticipationOut, 401: ErrorResponse, 403: ErrorResponse, 404: ErrorResponse,
              409: ErrorResponse},
    by_alias=True,
    auth=bearer,
    operation_id="registerToEvent",
)  # fmt: skip
def register(request: HttpRequest, event_id: UUID) -> ParticipationOut:
    """SEA-02 — s'inscrire ; s'inscrire deux fois ne change rien."""
    return ParticipationOut.of(services.register(current_user(request), event_id))


@router.delete(
    "/events/{event_id}/registration",
    response={200: ParticipationOut, 401: ErrorResponse, 403: ErrorResponse, 404: ErrorResponse,
              409: ErrorResponse},
    by_alias=True,
    auth=bearer,
    operation_id="unregisterFromEvent",
)  # fmt: skip
def unregister(request: HttpRequest, event_id: UUID) -> ParticipationOut:
    """SEA-02 — se désinscrire avant le début, tant que la présence n'est pas enregistrée."""
    services.unregister(current_user(request), event_id)
    return ParticipationOut.of(None)


@router.get(
    "/events/{event_id}/checkin-code",
    response={200: CheckinCodeOut, 401: ErrorResponse, 403: ErrorResponse, 404: ErrorResponse,
              409: ErrorResponse},
    by_alias=True,
    auth=bearer,
    operation_id="getEventCheckinCode",
)  # fmt: skip
def checkin_code(request: HttpRequest, event_id: UUID) -> CheckinCodeOut:
    """RG-SEA-03 — code courant du QR, pour l'animateur ou un modérateur."""
    code, remaining = services.current_code(current_user(request), event_id)
    return CheckinCodeOut(code=code, expires_in=remaining)


@router.post(
    "/events/{event_id}/checkins",
    response={201: ParticipationOut, 401: ErrorResponse, 403: ErrorResponse, 404: ErrorResponse,
              409: ErrorResponse, 422: ErrorResponse, 429: ErrorResponse},
    by_alias=True,
    auth=bearer,
    operation_id="checkInToEvent",
)  # fmt: skip
def check_in(request: HttpRequest, event_id: UUID, payload: CheckinIn) -> Status[ParticipationOut]:
    """SEA-04, SEA-05 — pointer sa présence (code et position), en ligne ou à la synchronisation."""
    participant = services.check_in(
        current_user(request),
        event_id,
        code=payload.code,
        lat=payload.lat,
        lng=payload.lng,
        offline=payload.offline,
        device_time=payload.device_time,
    )
    return Status(201, ParticipationOut.of(participant))


@router.post(
    "/events/{event_id}/close",
    response={200: EventOut, 401: ErrorResponse, 403: ErrorResponse, 404: ErrorResponse,
              409: ErrorResponse},
    by_alias=True,
    auth=bearer,
    operation_id="closeEvent",
)  # fmt: skip
def close_event(request: HttpRequest, event_id: UUID, payload: CloseIn) -> EventOut:
    """SEA-07, RG-SEA-07 — clôturer : la séance part dans la file des revues."""
    services.close(current_user(request), event_id, accept_late=payload.accept_late)
    return _detail(event_id, request)


@router.get(
    "/me/events",
    response={200: list[MyEventOut], 401: ErrorResponse},
    by_alias=True,
    auth=bearer,
    tags=["Moi"],
    operation_id="listMyEvents",
)  # fmt: skip
def my_events(request: HttpRequest) -> list[MyEventOut]:
    """Mes séances : inscriptions et présences."""
    return [MyEventOut.of(row) for row in services.my_events(current_user(request))]


@reviews_router.get(
    "/reviews/queue",
    response={200: ReviewQueueOut, 401: ErrorResponse, 403: ErrorResponse},
    by_alias=True,
    auth=bearer,
    operation_id="getReviewQueue",
)  # fmt: skip
def review_queue(request: HttpRequest) -> ReviewQueueOut:
    """P7, RG-SEA-09 — séances à évaluer dans les autres quartiers de ma commune."""
    user = current_user(request)
    events = services.review_queue(user)
    return ReviewQueueOut.of(events, services.active_claim(user))


@reviews_router.post(
    "/reviews/{event_id}/claim",
    response={200: ClaimOut, 401: ErrorResponse, 403: ErrorResponse, 404: ErrorResponse,
              409: ErrorResponse},
    by_alias=True,
    auth=bearer,
    operation_id="claimReview",
)  # fmt: skip
def claim_review(request: HttpRequest, event_id: UUID) -> ClaimOut:
    """RG-SEA-09 — prendre une séance : elle m'est réservée 24 h."""
    return ClaimOut.of(services.claim(current_user(request), event_id))


@reviews_router.post(
    "/reviews/{event_id}",
    response={200: EventSummaryOut, 401: ErrorResponse, 403: ErrorResponse, 404: ErrorResponse,
              409: ErrorResponse, 422: ErrorResponse},
    by_alias=True,
    auth=bearer,
    operation_id="submitReview",
)  # fmt: skip
def submit_review(request: HttpRequest, event_id: UUID, payload: ReviewIn) -> EventSummaryOut:
    """RG-SEA-10 — rendre la revue : valide ou invalide, note de propreté, commentaire."""
    services.submit_review(
        current_user(request),
        event_id,
        is_valid=payload.is_valid,
        cleanliness=payload.cleanliness_score,
        comment=payload.comment,
    )
    return EventSummaryOut.of(services.by_id(event_id))
