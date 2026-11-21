from datetime import date, datetime
from typing import Literal
from uuid import UUID

from pydantic import Field

from apps.core.schemas import ApiSchema
from apps.geo.schemas import QuartierRef
from apps.projects import services
from apps.projects.models import AllocationRequest, Project
from apps.uploads import services as uploads
from apps.uploads.models import Media
from apps.uploads.storage import public_url
from apps.users.models import User

ProjectCategory = Literal["SALUBRITE", "EQUIPEMENT", "ECLAIRAGE", "EAU", "VOIRIE", "ESPACE_VERT",
                          "EDUCATION", "AUTRE"]  # fmt: skip
ProjectStatus = Literal["DRAFT", "VOTING", "FUNDRAISING", "IN_PROGRESS", "COMPLETED", "CANCELLED"]
AllocationStatus = Literal["PENDING", "APPROVED", "REJECTED"]


class BudgetLineIn(ApiSchema):
    label: str = Field(min_length=2, max_length=140)
    quantity: int = Field(gt=0, le=100_000)
    unit_price: int = Field(gt=0, le=100_000_000, description="Prix unitaire en FCFA.")


class ProjectIn(ApiSchema):
    title: str = Field(min_length=3, max_length=140)
    category: ProjectCategory
    description: str = Field("", max_length=4000)
    start_date: date | None = None
    end_date: date | None = None
    budget: list[BudgetLineIn] = Field(min_length=1, max_length=50)

    def to_input(self) -> services.ProjectInput:
        return services.ProjectInput(
            title=self.title,
            category=self.category,
            description=self.description,
            start_date=self.start_date,
            end_date=self.end_date,
            budget=[
                services.BudgetLine(b.label.strip(), b.quantity, b.unit_price) for b in self.budget
            ],
        )


class ProjectPatchIn(ApiSchema):
    """Champs absents : inchangés. Un budget envoyé remplace toutes les lignes."""

    title: str | None = Field(None, min_length=3, max_length=140)
    category: ProjectCategory | None = None
    description: str | None = Field(None, max_length=4000)
    start_date: date | None = None
    end_date: date | None = None
    budget: list[BudgetLineIn] | None = Field(None, min_length=1, max_length=50)
    cover_id: UUID | None = None

    def to_input(self) -> services.ProjectInput:
        budget = self.budget
        return services.ProjectInput(
            title=self.title,
            category=self.category,
            description=self.description,
            start_date=self.start_date,
            end_date=self.end_date,
            budget=None
            if budget is None
            else [services.BudgetLine(b.label.strip(), b.quantity, b.unit_price) for b in budget],
            cover_id=self.cover_id,
        )


class CancelIn(ApiSchema):
    reason: str = Field("", max_length=500, description="Motif, obligatoire pour l'animateur.")


class AllocationIn(ApiSchema):
    amount: int = Field(gt=0, le=100_000_000)


class AllocationDecisionIn(ApiSchema):
    approve: bool
    action_token: str = Field(min_length=10, max_length=2000)


class BudgetLineOut(ApiSchema):
    label: str
    quantity: int
    unit_price: int
    total: int


class PhotoOut(ApiSchema):
    id: UUID
    url: str | None
    thumb_url: str | None

    @classmethod
    def of(cls, media: Media) -> "PhotoOut":
        return cls(
            id=media.id, url=public_url(media.public_key), thumb_url=public_url(media.thumb_key)
        )


class AllocationOut(ApiSchema):
    id: UUID
    amount: int
    status: AllocationStatus
    requested_by: str = Field(description="Nom du trésorier (rôle public, RG-ROL-05).")
    decided_by: str | None
    created_at: datetime
    decided_at: datetime | None
    can_decide: bool = Field(description="La personne connectée peut valider ou refuser.")

    @classmethod
    def of(cls, allocation: AllocationRequest, viewer: User | None = None) -> "AllocationOut":
        return cls(
            id=allocation.id,
            amount=allocation.amount,
            status=allocation.status,  # type: ignore[arg-type]
            requested_by=allocation.requested_by.full_name,
            decided_by=allocation.approved_by.full_name if allocation.approved_by else None,
            created_at=allocation.created_at,
            decided_at=allocation.decided_at,
            can_decide=services.can_decide(viewer, allocation),
        )


class PermissionsOut(ApiSchema):
    can_edit: bool
    can_submit: bool
    can_start: bool
    can_complete: bool
    can_cancel: bool
    can_confirm_cancel: bool
    can_request_allocation: bool
    can_upload_photos: bool


def _ref(project: Project) -> QuartierRef:
    quartier = project.quartier
    return QuartierRef(id=quartier.id, slug=quartier.slug, name=quartier.name)


class ProjectSummaryOut(ApiSchema):
    id: UUID
    slug: str
    title: str
    category: ProjectCategory
    status: ProjectStatus
    goal_amount: int
    collected: int = Field(description="Dons et allocations reçus, nets de frais (PRJ-03).")
    cover: PhotoOut | None
    quartier: QuartierRef
    start_date: date | None
    end_date: date | None
    created_at: datetime

    @classmethod
    def of(cls, project: Project) -> "ProjectSummaryOut":
        cover = (
            project.cover if project.cover and project.cover.status == Media.Status.READY else None
        )
        return cls(
            id=project.id,
            slug=project.slug,
            title=project.title,
            category=project.category,  # type: ignore[arg-type]
            status=project.status,  # type: ignore[arg-type]
            goal_amount=project.goal_amount,
            collected=services.funds(project).collected,
            cover=PhotoOut.of(cover) if cover else None,
            quartier=_ref(project),
            start_date=project.start_date,
            end_date=project.end_date,
            created_at=project.created_at,
        )


class ProjectPageOut(ApiSchema):
    items: list[ProjectSummaryOut]
    next_cursor: str | None


class ProjectOut(ProjectSummaryOut):
    description: str
    balance: int = Field(description="Solde du sous-compte projet, calculé par le registre.")
    budget: list[BudgetLineOut]
    before_photos: list[PhotoOut]
    after_photos: list[PhotoOut]
    created_by: str = Field(description="Nom de l'animateur (rôle public, RG-ROL-05).")
    cancelled_reason: str
    cancel_requested: bool
    completed_at: datetime | None
    allocations: list[AllocationOut]
    vote_threshold: int
    min_after_photos: int
    permissions: PermissionsOut

    @classmethod
    def build(cls, project: Project, viewer: User | None) -> "ProjectOut":
        from apps.parameters.services import get_int

        summary = ProjectSummaryOut.of(project)
        funds = services.funds(project)
        allowed = services.permissions(viewer, project)
        return cls(
            **summary.model_dump(),
            description=project.description,
            balance=funds.balance,
            budget=[
                BudgetLineOut(
                    label=b.label, quantity=b.quantity, unit_price=b.unit_price, total=b.total
                )
                for b in project.budget_items.order_by("position", "label")
            ],
            before_photos=[
                PhotoOut.of(m) for m in uploads.ready_for(project, Media.Purpose.BEFORE)
            ],
            after_photos=[PhotoOut.of(m) for m in uploads.ready_for(project, Media.Purpose.AFTER)],
            created_by=project.created_by.full_name,
            cancelled_reason=project.cancelled_reason
            if project.status == Project.Status.CANCELLED or project.cancel_requested_at
            else "",
            cancel_requested=project.cancel_requested_at is not None
            and project.status in services.ACTIVE_STATES,
            completed_at=project.completed_at,
            allocations=[AllocationOut.of(a, viewer) for a in services.allocations(project)],
            vote_threshold=get_int("vote.threshold_amount", 100_000),
            min_after_photos=get_int("project.min_after_photos", 2),
            permissions=PermissionsOut(**allowed.__dict__),
        )
