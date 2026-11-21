"""Routes des projets (B10). La logique est dans `services` ; ici, validation et droits."""

from uuid import UUID

from django.http import HttpRequest
from django.utils.translation import gettext as _
from ninja import Header, Query, Router, Status
from pydantic import Field

from apps.core.errors import ApiError
from apps.core.idempotency import parse_key
from apps.core.schemas import ApiSchema, ErrorResponse
from apps.geo import services as geo
from apps.projects import services
from apps.projects.models import Project
from apps.projects.schemas import (
    AllocationDecisionIn,
    AllocationIn,
    AllocationOut,
    CancelIn,
    ProjectIn,
    ProjectOut,
    ProjectPageOut,
    ProjectPatchIn,
    ProjectSummaryOut,
)
from apps.users.auth import bearer, current_user, optional_user

router = Router(tags=["Projets"])
PAGE_DEFAULT, PAGE_MAX = 20, 100


class PageQuery(ApiSchema):
    cursor: str | None = None
    limit: int = Field(PAGE_DEFAULT, ge=1, le=PAGE_MAX)


def _uuid(ref: str) -> UUID:
    try:
        return UUID(ref)
    except ValueError:
        raise ApiError("NOT_FOUND", _("Ce projet est introuvable."), 404) from None


def _detail(project_id: UUID, request: HttpRequest) -> ProjectOut:
    project = Project.objects.select_related("quartier", "cover", "created_by").get(pk=project_id)
    return ProjectOut.build(project, optional_user(request))


@router.get(
    "/quartiers/{quartier_id}/projects",
    response={200: ProjectPageOut, 401: ErrorResponse, 404: ErrorResponse},
    by_alias=True,
    auth=None,
    operation_id="listQuartierProjects",
)  # fmt: skip
def list_projects(
    request: HttpRequest, quartier_id: UUID, query: Query[PageQuery]
) -> ProjectPageOut:
    """PRJ-03 — projets du quartier, du plus récent au plus ancien ; brouillons pour l'équipe."""
    geo.get_visible(quartier_id)
    offset = int(query.cursor) if query.cursor and query.cursor.isdigit() else 0
    page = list(
        services.visible(optional_user(request), quartier_id)[offset : offset + query.limit + 1]
    )
    more = len(page) > query.limit
    return ProjectPageOut(
        items=[ProjectSummaryOut.of(project) for project in page[: query.limit]],
        next_cursor=str(offset + query.limit) if more else None,
    )


@router.get(
    "/projects/{ref}",
    response={200: ProjectOut, 401: ErrorResponse, 404: ErrorResponse},
    by_alias=True,
    auth=None,
    operation_id="getProject",
)  # fmt: skip
def get_project(request: HttpRequest, ref: str) -> ProjectOut:
    """PRJ-03 — page projet (`ref` = adresse courte) : budget, progression, photos, allocations
    et actions permises."""
    viewer = optional_user(request)
    return ProjectOut.build(services.by_slug(ref, viewer), viewer)


@router.post(
    "/projects",
    response={201: ProjectOut, 401: ErrorResponse, 403: ErrorResponse, 422: ErrorResponse},
    by_alias=True,
    auth=bearer,
    operation_id="createProject",
)  # fmt: skip
def create_project(request: HttpRequest, payload: ProjectIn) -> Status[ProjectOut]:
    """PRJ-01 — un animateur crée un brouillon dans son quartier ; objectif = budget (RG-PRJ-01)."""
    project = services.create(current_user(request), payload.to_input())
    return Status(201, _detail(project.pk, request))


@router.patch(
    "/projects/{ref}",
    response={200: ProjectOut, 401: ErrorResponse, 403: ErrorResponse, 404: ErrorResponse,
              409: ErrorResponse, 422: ErrorResponse},
    by_alias=True,
    auth=bearer,
    operation_id="updateProject",
)  # fmt: skip
def update_project(request: HttpRequest, ref: str, payload: ProjectPatchIn) -> ProjectOut:
    """Modifier le brouillon (`ref` = identifiant) ; une ligne de budget changée met à jour
    l'objectif (CA-PRJ-01). Même chemin que la lecture par adresse courte (B10)."""
    project_id = _uuid(ref)
    services.update(current_user(request), project_id, payload.to_input())
    return _detail(project_id, request)


@router.post(
    "/projects/{project_id}/submit",
    response={200: ProjectOut, 401: ErrorResponse, 403: ErrorResponse, 404: ErrorResponse,
              409: ErrorResponse},
    by_alias=True,
    auth=bearer,
    operation_id="submitProject",
)  # fmt: skip
def submit_project(request: HttpRequest, project_id: UUID) -> ProjectOut:
    """PRJ-02 — soumettre : vote si l'objectif atteint le seuil (RG-PRJ-02), sinon collecte."""
    services.submit(current_user(request), project_id)
    return _detail(project_id, request)


@router.post(
    "/projects/{project_id}/start",
    response={200: ProjectOut, 401: ErrorResponse, 403: ErrorResponse, 404: ErrorResponse,
              409: ErrorResponse},
    by_alias=True,
    auth=bearer,
    operation_id="startProject",
)  # fmt: skip
def start_project(request: HttpRequest, project_id: UUID) -> ProjectOut:
    """PRJ-02 — en collecte → en cours."""
    services.start(current_user(request), project_id)
    return _detail(project_id, request)


@router.post(
    "/projects/{project_id}/complete",
    response={200: ProjectOut, 401: ErrorResponse, 403: ErrorResponse, 404: ErrorResponse,
              409: ErrorResponse, 422: ErrorResponse},
    by_alias=True,
    auth=bearer,
    operation_id="completeProject",
)  # fmt: skip
def complete_project(
    request: HttpRequest,
    project_id: UUID,
    idempotency_key: str = Header(..., alias="Idempotency-Key"),  # type: ignore[type-arg]
) -> ProjectOut:
    """PRJ-05 — terminer avec 2 photos « après » ; le reliquat retourne au coffre (CA-PRJ-02)."""
    services.complete(current_user(request), project_id, parse_key(idempotency_key))
    return _detail(project_id, request)


@router.post(
    "/projects/{project_id}/cancel",
    response={200: ProjectOut, 401: ErrorResponse, 403: ErrorResponse, 404: ErrorResponse,
              409: ErrorResponse, 422: ErrorResponse},
    by_alias=True,
    auth=bearer,
    operation_id="cancelProject",
)  # fmt: skip
def cancel_project(
    request: HttpRequest,
    project_id: UUID,
    payload: CancelIn,
    idempotency_key: str = Header(..., alias="Idempotency-Key"),  # type: ignore[type-arg]
) -> ProjectOut:
    """RG-PRJ-06 — l'animateur demande (motif) ; un trésorier confirme (reliquat au coffre)."""
    services.cancel(current_user(request), project_id, payload.reason, parse_key(idempotency_key))
    return _detail(project_id, request)


@router.post(
    "/projects/{project_id}/allocations",
    response={201: AllocationOut, 401: ErrorResponse, 403: ErrorResponse, 404: ErrorResponse,
              409: ErrorResponse, 422: ErrorResponse},
    by_alias=True,
    auth=bearer,
    operation_id="requestAllocation",
)  # fmt: skip
def request_allocation(
    request: HttpRequest, project_id: UUID, payload: AllocationIn
) -> Status[AllocationOut]:
    """PRJ-04 — un trésorier demande une allocation du coffre vers le projet."""
    user = current_user(request)
    allocation = services.request_allocation(user, project_id, payload.amount)
    allocation = services.allocations(allocation.project).get(pk=allocation.pk)
    return Status(201, AllocationOut.of(allocation, user))


@router.post(
    "/allocations/{allocation_id}/decision",
    response={200: AllocationOut, 401: ErrorResponse, 403: ErrorResponse, 404: ErrorResponse,
              409: ErrorResponse, 422: ErrorResponse},
    by_alias=True,
    auth=bearer,
    operation_id="decideAllocation",
)  # fmt: skip
def decide_allocation(
    request: HttpRequest,
    allocation_id: UUID,
    payload: AllocationDecisionIn,
    idempotency_key: str = Header(..., alias="Idempotency-Key"),  # type: ignore[type-arg]
) -> AllocationOut:
    """RG-PRJ-04 — un second trésorier décide, avec le jeton d'action reçu par code SMS."""
    user = current_user(request)
    allocation = services.decide_allocation(
        user,
        allocation_id,
        approve=payload.approve,
        action_token=payload.action_token,
        key=parse_key(idempotency_key),
    )
    allocation = services.allocations(allocation.project).get(pk=allocation.pk)
    return AllocationOut.of(allocation, user)
