"""Routes publiques de transparence (B10, A8.11). Aucune donnée personnelle n'y figure."""

from uuid import UUID

from django.http import HttpRequest
from ninja import Query, Router
from pydantic import Field

from apps.core.schemas import ApiSchema, ErrorResponse
from apps.transparency import public
from apps.transparency.schemas import (
    DigestListOut,
    DigestOut,
    LedgerPageOut,
    SummaryOut,
    TrustOut,
)

router = Router(tags=["Transparence"])


class PageQuery(ApiSchema):
    cursor: str | None = Field(None, max_length=200)
    limit: int | None = Field(None, ge=1, le=100)


class DigestQuery(ApiSchema):
    limit: int = Field(30, ge=1, le=90)


@router.get(
    "/quartiers/{quartier_id}/ledger",
    response={200: LedgerPageOut, 404: ErrorResponse, 422: ErrorResponse},
    by_alias=True,
    auth=None,
    operation_id="getQuartierLedger",
)
def quartier_ledger(
    request: HttpRequest, quartier_id: UUID, page: Query[PageQuery]
) -> LedgerPageOut:
    """TRA-01 — registre public du coffre d'un quartier, avec le solde après chaque mouvement."""
    return LedgerPageOut.of(public.quartier_ledger(quartier_id, page.cursor, page.limit))


@router.get(
    "/projects/{project_id}/ledger",
    response={200: LedgerPageOut, 404: ErrorResponse, 422: ErrorResponse},
    by_alias=True,
    auth=None,
    operation_id="getProjectLedger",
)
def project_ledger(request: HttpRequest, project_id: UUID, page: Query[PageQuery]) -> LedgerPageOut:
    """TRA-01 — registre public d'un projet."""
    return LedgerPageOut.of(public.project_ledger(project_id, page.cursor, page.limit))


@router.get(
    "/transparency/summary",
    response=SummaryOut,
    by_alias=True,
    auth=None,
    operation_id="getTransparencySummary",
)
def transparency_summary(request: HttpRequest) -> SummaryOut:
    """TRA-02 — totaux de la plateforme (cache 60 s)."""
    return SummaryOut.of(public.summary())


@router.get(
    "/transparency/digests",
    response=DigestListOut,
    by_alias=True,
    auth=None,
    operation_id="listDailyDigests",
)
def transparency_digests(request: HttpRequest, query: Query[DigestQuery]) -> DigestListOut:
    """TRA-04 — empreintes quotidiennes du registre et format de l'empreinte."""
    return DigestListOut(
        hash_format=public.HASH_FORMAT,
        items=[DigestOut.of(digest) for digest in public.digests(query.limit)],
    )


@router.get(
    "/quartiers/{quartier_id}/trust",
    response={200: TrustOut, 404: ErrorResponse},
    by_alias=True,
    auth=None,
    operation_id="getQuartierTrust",
)
def quartier_trust(request: HttpRequest, quartier_id: UUID) -> TrustOut:
    """TRA-03 — indicateurs de confiance du quartier."""
    return TrustOut.of(public.trust(quartier_id))
