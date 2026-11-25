"""Routes des signalements (B10). La logique est dans `services` ; ici, validation et droits.
L'auteur d'un signalement n'apparaît dans aucune réponse publique."""

from uuid import UUID

from django.http import HttpRequest
from django.utils.translation import gettext as _
from ninja import Header, Query, Router, Status
from pydantic import Field

from apps.core.errors import ApiError
from apps.core.idempotency import parse_key
from apps.core.schemas import ApiSchema, ErrorResponse
from apps.reports import services
from apps.reports.schemas import (
    ConfirmIn,
    EventReportsIn,
    MyReportOut,
    ReportIn,
    ReportOut,
    ReportPageOut,
    ReportSummaryOut,
)
from apps.users.auth import bearer, current_user, optional_user

router = Router(tags=["Signalements"])
PAGE_DEFAULT, PAGE_MAX = 50, 200
STATUSES = "OPEN|CONFIRMED|IN_PROGRESS|RESOLVED"
CATEGORIES = "DECHETS|CANIVEAU|ECLAIRAGE|EAU|VOIRIE|AUTRE"
NUMBER = r"-?\d+(\.\d+)?"


class ReportListQuery(ApiSchema):
    status: str | None = Field(
        None,
        pattern=f"^({STATUSES})(,({STATUSES}))*$",
        description="Statuts séparés par des virgules.",
    )
    category: str | None = Field(None, pattern=f"^({CATEGORIES})(,({CATEGORIES}))*$")
    quartier_id: UUID | None = None
    bbox: str | None = Field(
        None,
        pattern=f"^{NUMBER},{NUMBER},{NUMBER},{NUMBER}$",
        description="Zone visible de la carte : ouest,sud,est,nord (degrés).",
    )
    cursor: str | None = None
    limit: int = Field(PAGE_DEFAULT, ge=1, le=PAGE_MAX)

    def filters(self) -> services.Filters:
        bbox = None
        if self.bbox:
            west, south, east, north = (float(part) for part in self.bbox.split(","))
            if not (-180 <= west < east <= 180 and -90 <= south < north <= 90):
                raise ApiError(
                    "VALIDATION_ERROR",
                    _("Zone de carte invalide."),
                    422,
                    [{"field": "bbox", "code": "invalid"}],
                )
            bbox = (west, south, east, north)
        return services.Filters(
            statuses=tuple(self.status.split(",")) if self.status else services.LISTED,
            categories=tuple(self.category.split(",")) if self.category else (),
            quartier_id=self.quartier_id,
            bbox=bbox,
        )


def _detail(report_id: UUID, request: HttpRequest) -> ReportOut:
    viewer = optional_user(request)
    return ReportOut.build(services.by_id(report_id, viewer), viewer)


@router.get(
    "/reports",
    response={200: ReportPageOut, 422: ErrorResponse},
    by_alias=True,
    auth=None,
    operation_id="listReports",
)  # fmt: skip
def list_reports(request: HttpRequest, query: Query[ReportListQuery]) -> ReportPageOut:
    """SIG-04 — liste et carte : statut, catégorie, quartier et zone visible."""
    offset = int(query.cursor) if query.cursor and query.cursor.isdigit() else 0
    page = list(services.search(query.filters())[offset : offset + query.limit + 1])
    more = len(page) > query.limit
    return ReportPageOut(
        items=ReportSummaryOut.many(page[: query.limit]),
        next_cursor=str(offset + query.limit) if more else None,
    )


@router.get(
    "/reports/{report_id}",
    response={200: ReportOut, 401: ErrorResponse, 404: ErrorResponse},
    by_alias=True,
    auth=None,
    operation_id="getReport",
)  # fmt: skip
def get_report(request: HttpRequest, report_id: UUID) -> ReportOut:
    """Page signalement : photo, statut, confirmations, résolution et actions permises."""
    return _detail(report_id, request)


@router.post(
    "/reports",
    response={200: ReportOut, 201: ReportOut, 401: ErrorResponse, 403: ErrorResponse,
              422: ErrorResponse, 429: ErrorResponse},
    by_alias=True,
    auth=bearer,
    operation_id="createReport",
)  # fmt: skip
def create_report(
    request: HttpRequest,
    payload: ReportIn,
    idempotency_key: str | None = Header(None, alias="Idempotency-Key"),  # type: ignore[type-arg]
) -> Status[ReportOut]:
    """SIG-01 — créer le signalement, puis envoyer sa photo : il devient public quand elle est
    vérifiée. Avec la même clé `Idempotency-Key`, un envoi rejoué rend le même signalement."""
    key = parse_key(idempotency_key) if idempotency_key else None
    report, created = services.create(current_user(request), payload.to_input(key))
    return Status(201 if created else 200, _detail(report.pk, request))


@router.post(
    "/reports/{report_id}/confirmations",
    response={200: ReportOut, 201: ReportOut, 401: ErrorResponse, 403: ErrorResponse,
              404: ErrorResponse, 409: ErrorResponse, 422: ErrorResponse},
    by_alias=True,
    auth=bearer,
    operation_id="confirmReport",
)  # fmt: skip
def confirm_report(request: HttpRequest, report_id: UUID, payload: ConfirmIn) -> Status[ReportOut]:
    """SIG-02 — « moi aussi », sur place (500 m). Confirmer deux fois ne change rien."""
    _report, created = services.confirm(
        current_user(request), report_id, lat=payload.lat, lng=payload.lng
    )
    return Status(201 if created else 200, _detail(report_id, request))


@router.post(
    "/reports/{report_id}/resolve",
    response={200: ReportOut, 401: ErrorResponse, 403: ErrorResponse, 404: ErrorResponse,
              409: ErrorResponse},
    by_alias=True,
    auth=bearer,
    operation_id="resolveReport",
)  # fmt: skip
def resolve_report(request: HttpRequest, report_id: UUID) -> ReportOut:
    """SIG-05, CA-SIG-02 — résoudre par une action : une photo « après » prête est exigée."""
    services.resolve(current_user(request), report_id)
    return _detail(report_id, request)


@router.get(
    "/me/reports",
    response={200: list[MyReportOut], 401: ErrorResponse},
    by_alias=True,
    auth=bearer,
    operation_id="listMyReports",
)  # fmt: skip
def my_reports(request: HttpRequest) -> list[MyReportOut]:
    """Mes signalements, y compris ceux dont la photo n'est pas encore en ligne."""
    return MyReportOut.many_mine(list(services.mine(current_user(request))[:100]))


@router.get(
    "/events/{event_id}/reports",
    response={200: list[ReportSummaryOut], 404: ErrorResponse},
    by_alias=True,
    auth=None,
    operation_id="listEventReports",
)  # fmt: skip
def event_reports(request: HttpRequest, event_id: UUID) -> list[ReportSummaryOut]:
    """SEA-10 — signalements traités par une séance."""
    from apps.events import services as events

    events.by_id(event_id)
    return ReportSummaryOut.many(list(services.of_event(event_id)))


@router.put(
    "/events/{event_id}/reports",
    response={200: list[ReportSummaryOut], 401: ErrorResponse, 403: ErrorResponse,
              404: ErrorResponse, 409: ErrorResponse, 422: ErrorResponse},
    by_alias=True,
    auth=bearer,
    operation_id="setEventReports",
)  # fmt: skip
def set_event_reports(
    request: HttpRequest, event_id: UUID, payload: EventReportsIn
) -> list[ReportSummaryOut]:
    """SEA-10 — l'animateur choisit les signalements que la séance va traiter ; ils seront
    résolus si elle est validée."""
    linked = services.link_to_event(current_user(request), event_id, payload.report_ids)
    return ReportSummaryOut.many(linked)
