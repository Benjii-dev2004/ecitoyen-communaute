"""Routes d'adhésion et de suivi (B10). Le serveur vérifie toujours les droits (B7)."""

from uuid import UUID

from django.http import HttpRequest
from ninja import Router

from apps.communities import services
from apps.communities.schemas import FollowOut, MembershipOut, PositionIn, VouchIn, VouchOut
from apps.core.schemas import ErrorResponse
from apps.users.auth import bearer, current_user

router = Router(tags=["Adhésion"])


@router.put(
    "/quartiers/{quartier_id}/membership",
    response={200: MembershipOut, 401: ErrorResponse, 403: ErrorResponse, 404: ErrorResponse,
              409: ErrorResponse},
    by_alias=True,
    auth=bearer,
    operation_id="joinQuartier",
)  # fmt: skip
def join_quartier(request: HttpRequest, quartier_id: UUID) -> MembershipOut:
    """QRT-04, RG-QRT-02 — rejoindre ou changer de quartier (une fois par saison)."""
    return MembershipOut.of(services.join(current_user(request), quartier_id))


@router.post(
    "/membership/verify-gps",
    response={200: MembershipOut, 401: ErrorResponse, 403: ErrorResponse, 409: ErrorResponse,
              422: ErrorResponse},
    by_alias=True,
    auth=bearer,
    operation_id="verifyResidenceByGps",
)  # fmt: skip
def verify_gps(request: HttpRequest, payload: PositionIn) -> MembershipOut:
    """RG-QRT-03 — vérification par la position (jamais enregistrée)."""
    return MembershipOut.of(services.verify_by_gps(current_user(request), payload.lat, payload.lng))


@router.post(
    "/membership/vouch",
    response={200: VouchOut, 401: ErrorResponse, 403: ErrorResponse, 404: ErrorResponse,
              409: ErrorResponse, 422: ErrorResponse, 429: ErrorResponse},
    by_alias=True,
    auth=bearer,
    operation_id="vouchNeighbour",
)  # fmt: skip
def vouch(request: HttpRequest, payload: VouchIn) -> VouchOut:
    """RG-QRT-03 — un membre vérifié parraine un voisin ; deux parrainages le vérifient."""
    result = services.vouch(current_user(request), payload.phone)
    return VouchOut(vouchee_verified=result.vouchee_verified, vouches=result.vouches)


@router.post(
    "/quartiers/{quartier_id}/follow",
    response={200: FollowOut, 401: ErrorResponse, 403: ErrorResponse, 404: ErrorResponse},
    by_alias=True,
    auth=bearer,
    operation_id="followQuartier",
)
def follow(request: HttpRequest, quartier_id: UUID) -> FollowOut:
    """QRT-05 — suivre un quartier, sans droit de vote."""
    count = services.follow(current_user(request), quartier_id)
    return FollowOut(following=True, follower_count=count)


@router.delete(
    "/quartiers/{quartier_id}/follow",
    response={200: FollowOut, 401: ErrorResponse, 403: ErrorResponse, 404: ErrorResponse},
    by_alias=True,
    auth=bearer,
    operation_id="unfollowQuartier",
)
def unfollow(request: HttpRequest, quartier_id: UUID) -> FollowOut:
    """QRT-05 — ne plus suivre un quartier."""
    count = services.unfollow(current_user(request), quartier_id)
    return FollowOut(following=False, follower_count=count)
