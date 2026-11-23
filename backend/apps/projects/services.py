"""A8.5 — projets : budget ligne par ligne, cycle de vie, allocations du coffre validées par deux
trésoriers, clôture avec photos et annulation ; le reliquat retourne toujours au coffre (B5)."""

from dataclasses import dataclass
from datetime import date
from uuid import UUID

from django.db import transaction
from django.db.models import QuerySet, Sum
from django.utils import timezone
from django.utils.text import slugify
from django.utils.translation import gettext as _

from apps.audit import services as audit
from apps.communities.models import Membership
from apps.core.errors import ApiError
from apps.geo import services as geo
from apps.geo.models import Quartier
from apps.ledger import services as ledger
from apps.ledger.models import LedgerAccount, LedgerLine, LedgerTransaction
from apps.notifications import services as notifications
from apps.notifications.sms_texts import SMS_MAX_LENGTH, fcfa, plain_text
from apps.parameters.services import get_int
from apps.projects.models import AllocationRequest, BudgetItem, Project
from apps.uploads import services as uploads
from apps.uploads.models import Media
from apps.users.models import User

OPEN_STATES = (Project.Status.FUNDRAISING, Project.Status.IN_PROGRESS)
ACTIVE_STATES = (Project.Status.VOTING, *OPEN_STATES)
# Sorties d'un projet qui ne réduisent pas « collecté » : dépenses et reliquat rendu au coffre.
OUTFLOW_TYPES = (LedgerTransaction.Type.EXPENSE_PAYOUT, LedgerTransaction.Type.PROJECT_RELEASE)
MIN_REASON_LENGTH = 5
MIN_SMS_TITLE = 12


@dataclass(frozen=True)
class BudgetLine:
    label: str
    quantity: int
    unit_price: int


@dataclass
class ProjectInput:
    """Champs d'un projet ; `None` = inchangé lors d'une modification."""

    title: str | None = None
    category: str | None = None
    description: str | None = None
    start_date: date | None = None
    end_date: date | None = None
    budget: list[BudgetLine] | None = None
    cover_id: UUID | None = None


@dataclass(frozen=True)
class Funds:
    collected: int
    balance: int


@dataclass(frozen=True)
class Permissions:
    """Ce que la personne peut faire ; le serveur le vérifie de nouveau à chaque action."""

    can_edit: bool = False
    can_submit: bool = False
    can_start: bool = False
    can_complete: bool = False
    can_cancel: bool = False
    can_confirm_cancel: bool = False
    can_request_allocation: bool = False
    can_upload_photos: bool = False


# --- Rôles (A7) -------------------------------------------------------------------------------


def local_role(user: User | None, quartier_id: UUID) -> str | None:
    """Rôle en cours dans ce quartier (mandat non échu), ou None hors de son quartier."""
    if user is None:
        return None
    membership = Membership.objects.filter(user=user, quartier_id=quartier_id).first()
    if membership is None:
        return None
    if membership.role_until is not None and membership.role_until < timezone.localdate():
        return Membership.Role.MEMBER
    return membership.role


def _forbidden(message: str) -> ApiError:
    return ApiError("FORBIDDEN", message, 403)


def _require_animator(user: User, quartier_id: UUID) -> None:
    from apps.users.services import ensure_can_write

    ensure_can_write(user)
    if local_role(user, quartier_id) != Membership.Role.ANIMATOR:
        raise _forbidden(_("Seuls les animateurs du quartier gèrent ses projets."))


def _require_treasurer(user: User, quartier_id: UUID) -> None:
    from apps.users.services import ensure_can_write

    ensure_can_write(user)
    if local_role(user, quartier_id) != Membership.Role.TREASURER:
        raise _forbidden(_("Seuls les trésoriers du quartier décident de ses fonds."))


# --- Budget et objectif (RG-PRJ-01) -----------------------------------------------------------


def goal_of(budget: list[BudgetLine]) -> int:
    """RG-PRJ-01 — objectif = somme des lignes (quantité × prix unitaire)."""
    return sum(line.quantity * line.unit_price for line in budget)


def _check(data: ProjectInput, project: Project | None = None) -> None:
    budget = data.budget
    if budget is not None and (not budget or goal_of(budget) <= 0):
        raise ApiError(
            "VALIDATION_ERROR",
            _("Le budget doit compter au moins une ligne d’un montant positif."),
            422,
            [{"field": "budget", "code": "required"}],
        )
    start = data.start_date or (project.start_date if project else None)
    end = data.end_date or (project.end_date if project else None)
    if start and end and end < start:
        raise ApiError(
            "VALIDATION_ERROR",
            _("La date de fin doit suivre la date de début."),
            422,
            [{"field": "endDate", "code": "invalid"}],
        )


def _unique_slug(title: str) -> str:
    base = slugify(title)[:140].strip("-") or "projet"
    slug, suffix = base, 2
    while Project.objects.filter(slug=slug).exists():
        slug, suffix = f"{base}-{suffix}", suffix + 1
    return slug


def _replace_budget(project: Project, budget: list[BudgetLine]) -> None:
    project.budget_items.all().delete()
    BudgetItem.objects.bulk_create(
        BudgetItem(
            project=project,
            position=position,
            label=line.label,
            quantity=line.quantity,
            unit_price=line.unit_price,
        )
        for position, line in enumerate(budget)
    )
    project.goal_amount = goal_of(budget)


def _snapshot(project: Project) -> dict[str, object]:
    return {"status": project.status, "goal": project.goal_amount, "title": project.title}


# --- Création et modification du brouillon (PRJ-01, CA-PRJ-01) --------------------------------


def create(user: User, data: ProjectInput) -> Project:
    membership = Membership.objects.filter(user=user).select_related("quartier").first()
    if membership is None:
        raise _forbidden(_("Seuls les animateurs du quartier gèrent ses projets."))
    _require_animator(user, membership.quartier_id)
    assert data.title and data.category and data.budget is not None
    _check(data)
    with transaction.atomic():
        project = Project(
            quartier=membership.quartier,
            title=data.title.strip(),
            slug=_unique_slug(data.title),
            description=(data.description or "").strip(),
            category=data.category,
            start_date=data.start_date,
            end_date=data.end_date,
            created_by=user,
            goal_amount=goal_of(data.budget),
        )
        project.save()
        _replace_budget(project, data.budget)
        audit.record(
            "project.create", "projects.Project", str(project.pk), actor_id=user.pk,
            after=_snapshot(project),
        )  # fmt: skip
    return project


def _locked(project_id: UUID) -> Project:
    project = (
        Project.objects.select_for_update(of=("self",))
        .select_related("quartier")
        .filter(pk=project_id, quartier__is_active=True)
        .first()
    )
    if project is None:
        raise ApiError("NOT_FOUND", _("Ce projet est introuvable."), 404)
    return project


def _wrong_state(message: str) -> ApiError:
    return ApiError("PROJECT_WRONG_STATE", message, 409)


def update(user: User, project_id: UUID, data: ProjectInput) -> Project:
    """Modifier le brouillon ; changer une ligne de budget recalcule l'objectif (CA-PRJ-01)."""
    with transaction.atomic():
        project = _locked(project_id)
        _require_animator(user, project.quartier_id)
        if project.status != Project.Status.DRAFT:
            raise _wrong_state(_("Seul un brouillon peut être modifié."))
        _check(data, project)
        before = _snapshot(project)
        for field in ("category", "start_date", "end_date"):
            value = getattr(data, field)
            if value is not None:
                setattr(project, field, value)
        if data.title is not None:
            project.title = data.title.strip()
        if data.description is not None:
            project.description = data.description.strip()
        if data.budget is not None:
            _replace_budget(project, data.budget)
        if data.cover_id is not None:
            project.cover = _cover(project, data.cover_id)
        project.save()
        audit.record(
            "project.update", "projects.Project", str(project.pk), actor_id=user.pk,
            before=before, after=_snapshot(project),
        )  # fmt: skip
    return project


def _cover(project: Project, media_id: UUID) -> Media:
    media = uploads.ready_for(project, Media.Purpose.COVER).filter(pk=media_id).first()
    if media is None:
        raise ApiError(
            "VALIDATION_ERROR",
            _("Cette photo de couverture n’est pas prête ou ne concerne pas ce projet."),
            422,
            [{"field": "coverId", "code": "invalid"}],
        )
    return media


# --- Cycle de vie (PRJ-02) --------------------------------------------------------------------


def _project_account(project: Project) -> LedgerAccount:
    return ledger.open_account(
        LedgerAccount.Type.PROJECT, f"Projet — {project.title}", project_id=project.pk
    )


def _coffre(quartier: Quartier) -> LedgerAccount:
    return ledger.open_account(
        LedgerAccount.Type.QUARTIER_COFFRE, f"Coffre — {quartier.name}", quartier_id=quartier.pk
    )


def _transition(user: User, project: Project, status: str, action: str) -> Project:
    before = _snapshot(project)
    project.status = status
    project.save(update_fields=["status", "updated_at"])
    audit.record(
        action, "projects.Project", str(project.pk), actor_id=user.pk, before=before,
        after=_snapshot(project),
    )  # fmt: skip
    return project


def submit(user: User, project_id: UUID) -> Project:
    """Brouillon → en vote (objectif ≥ seuil, RG-PRJ-02) ou en collecte (RG-PRJ-03)."""
    with transaction.atomic():
        project = _locked(project_id)
        _require_animator(user, project.quartier_id)
        if project.status != Project.Status.DRAFT:
            raise _wrong_state(_("Ce projet a déjà été soumis."))
        geo.ensure_accepts_donations(project.quartier)
        if project.goal_amount >= get_int("vote.threshold_amount", 100_000):
            return _transition(user, project, Project.Status.VOTING, "project.submit")
        limit = get_int("project.max_fundraising", 3)
        fundraising = Project.objects.filter(
            quartier_id=project.quartier_id, status=Project.Status.FUNDRAISING
        ).count()
        if fundraising >= limit:
            raise ApiError(
                "PROJECT_LIMIT_REACHED",
                _("Ce quartier a déjà %(limit)s projets en collecte. Terminez-en un d’abord.")
                % {"limit": limit},
                409,
            )
        _project_account(project)
        return _transition(user, project, Project.Status.FUNDRAISING, "project.submit")


def start(user: User, project_id: UUID) -> Project:
    """En collecte → en cours : les travaux ou les achats commencent."""
    with transaction.atomic():
        project = _locked(project_id)
        _require_animator(user, project.quartier_id)
        if project.status != Project.Status.FUNDRAISING:
            raise _wrong_state(_("Seul un projet en collecte peut démarrer."))
        return _transition(user, project, Project.Status.IN_PROGRESS, "project.start")


def funds(project: Project) -> Funds:
    """PRJ-03 — collecté (dons et allocations, nets de frais) et solde du sous-compte projet."""
    account = LedgerAccount.objects.filter(
        type=LedgerAccount.Type.PROJECT, project_id=project.pk
    ).first()
    if account is None:
        return Funds(collected=0, balance=0)
    collected = (
        LedgerLine.objects.filter(account=account)
        .exclude(transaction__type__in=OUTFLOW_TYPES)
        .aggregate(total=Sum("amount"))["total"]
    )
    return Funds(collected=int(collected or 0), balance=ledger.balance_of(account))


def _release(user: User, project: Project, reason: str = "") -> int:
    """Le reliquat du sous-compte projet retourne au coffre (B5) : solde du projet à zéro."""
    account = LedgerAccount.objects.filter(
        type=LedgerAccount.Type.PROJECT, project_id=project.pk
    ).first()
    remaining = ledger.balance_of(account) if account else 0
    if account is None or remaining <= 0:
        return 0
    ledger.record_transaction(
        type=LedgerTransaction.Type.PROJECT_RELEASE,
        description=f"Reliquat du projet « {project.title[:180]} »",
        movements=[
            ledger.Movement(account=account, amount=-remaining),
            ledger.Movement(account=_coffre(project.quartier), amount=remaining),
        ],
        reason=reason,
        created_by_id=user.pk,
    )
    return remaining


def _already(project: Project, key: UUID, status: str) -> bool:
    return project.closing_key == key and project.status == status


def complete(user: User, project_id: UUID, key: UUID) -> Project:
    """PRJ-05 — clôture avec au moins 2 photos « après » (RG-PRJ-05) ; reliquat au coffre et
    solde du projet à zéro dans la même transaction (CA-PRJ-02)."""
    with transaction.atomic():
        project = _locked(project_id)
        if _already(project, key, Project.Status.COMPLETED):
            return project
        _require_animator(user, project.quartier_id)
        if project.status != Project.Status.IN_PROGRESS:
            raise _wrong_state(_("Seul un projet en cours peut être terminé."))
        needed = get_int("project.min_after_photos", 2)
        if uploads.ready_for(project, Media.Purpose.AFTER).count() < needed:
            raise ApiError(
                "PROJECT_PHOTOS_MISSING",
                _("Ajoutez au moins %(count)s photos « après » pour terminer le projet.")
                % {"count": needed},
                409,
            )
        released = _release(user, project)
        project.completed_at = timezone.now()
        project.closing_key = key
        project.save(update_fields=["completed_at", "closing_key", "updated_at"])
        project = _transition(user, project, Project.Status.COMPLETED, "project.complete")
        transaction.on_commit(lambda: _tell_donors(project.pk, released))
    return project


def cancel(user: User, project_id: UUID, reason: str, key: UUID) -> Project:
    """RG-PRJ-06 — l'animateur demande l'annulation avec un motif, un trésorier la confirme :
    reliquat au coffre, donateurs prévenus. Un brouillon, sans argent, s'abandonne directement."""
    with transaction.atomic():
        project = _locked(project_id)
        if _already(project, key, Project.Status.CANCELLED):
            return project
        role = local_role(user, project.quartier_id)
        from apps.users.services import ensure_can_write

        ensure_can_write(user)
        if project.status not in (Project.Status.DRAFT, *ACTIVE_STATES):
            raise _wrong_state(_("Ce projet est déjà clos."))
        if role == Membership.Role.ANIMATOR:
            reason = reason.strip()
            if len(reason) < MIN_REASON_LENGTH:
                raise ApiError(
                    "VALIDATION_ERROR",
                    _("Indiquez le motif de l’annulation."),
                    422,
                    [{"field": "reason", "code": "required"}],
                )
            project.cancelled_reason = reason
            if project.status == Project.Status.DRAFT:
                project.closing_key = key
                project.save(update_fields=["cancelled_reason", "closing_key", "updated_at"])
                return _transition(user, project, Project.Status.CANCELLED, "project.cancel")
            project.cancel_requested_by = user
            project.cancel_requested_at = timezone.now()
            project.save(
                update_fields=[
                    "cancelled_reason", "cancel_requested_by", "cancel_requested_at", "updated_at",
                ]
            )  # fmt: skip
            audit.record(
                "project.cancel_request", "projects.Project", str(project.pk), actor_id=user.pk,
                after={"reason": reason},
            )  # fmt: skip
            return project
        if role != Membership.Role.TREASURER:
            raise _forbidden(
                _("L’annulation est demandée par un animateur et confirmée par un trésorier.")
            )
        if project.cancel_requested_at is None or project.status == Project.Status.DRAFT:
            raise _wrong_state(_("Aucune demande d’annulation à confirmer."))
        released = _release(user, project, reason=project.cancelled_reason)
        project.closing_key = key
        project.save(update_fields=["closing_key", "updated_at"])
        project = _transition(user, project, Project.Status.CANCELLED, "project.cancel")
        transaction.on_commit(lambda: _tell_donors(project.pk, released))
    return project


def _tell_donors(project_id: UUID, released: int) -> None:
    """A9 « projet terminé / annulé » : SMS et notification aux donateurs du projet."""
    from apps.payments.models import Donation

    project = Project.objects.select_related("quartier").get(pk=project_id)
    donations = Donation.objects.filter(
        project=project, status=Donation.Status.SUCCEEDED
    ).select_related("donor")
    link = f"{_app_url()}/p/{project.slug}"
    place = plain_text(project.quartier.name, 24)
    if project.status == Project.Status.COMPLETED:
        frame = "eCitoyen : le projet {title} est termine. Photos et comptes : {link}"
        heading, body = (
            "Projet terminé",
            (f"« {project.title} » est terminé : photos et comptes sont sur sa page."),
        )
    else:
        frame = "eCitoyen : projet {title} annule. Reste des fonds au coffre de {place}. {link}"
        heading, body = (
            "Projet annulé",
            (
                f"« {project.title} » est annulé : {project.cancelled_reason} "
                f"Le reste des fonds ({fcfa(released)} FCFA) retourne au coffre du quartier."
            ),
        )
    # A9 : 160 caractères au plus ; le titre s'adapte pour que le lien reste entier.
    room = SMS_MAX_LENGTH - len(frame.format(title="", place=place, link=link))
    if room < MIN_SMS_TITLE:
        link = _app_url()
        room = SMS_MAX_LENGTH - len(frame.format(title="", place=place, link=link))
    sms = frame.format(title=plain_text(project.title, room), place=place, link=link)
    phones: set[str] = set()
    users: set[UUID] = set()
    for donation in donations:
        if donation.donor_phone and donation.donor_phone not in phones:
            phones.add(donation.donor_phone)
            locale = donation.donor.locale if donation.donor else "fr"
            notifications.queue_sms(
                phone=donation.donor_phone, locale=locale, template="project_closed", body=sms
            )
        if donation.donor_id and donation.donor_id not in users:
            users.add(donation.donor_id)
            notifications.notify(
                donation.donor_id,
                type=f"PROJECT_{project.status}",
                title=heading,
                body=body,
                data={"screen": "project", "slug": project.slug},
            )


def _app_url() -> str:
    from django.conf import settings

    return str(settings.APP_URL)


# --- Allocations du coffre (PRJ-04, RG-PRJ-04) ------------------------------------------------


def request_allocation(user: User, project_id: UUID, amount: int) -> AllocationRequest:
    """Un trésorier demande ; un second trésorier validera avec un code SMS."""
    with transaction.atomic():
        project = _locked(project_id)
        _require_treasurer(user, project.quartier_id)
        if project.status not in OPEN_STATES:
            raise _wrong_state(_("Seul un projet en collecte ou en cours reçoit des fonds."))
        geo.ensure_expenses_allowed(project.quartier)
        if AllocationRequest.objects.filter(
            project=project, status=AllocationRequest.Status.PENDING
        ).exists():
            raise ApiError(
                "ALLOCATION_PENDING",
                _("Une allocation attend déjà la décision d’un second trésorier."),
                409,
            )
        if ledger.balance_of(_coffre(project.quartier)) < amount:
            raise ApiError(
                "INSUFFICIENT_FUNDS", _("Le coffre du quartier n’a pas assez de fonds."), 409
            )
        allocation = AllocationRequest.objects.create(
            project=project, amount=amount, requested_by=user
        )
        audit.record(
            "allocation.request", "projects.AllocationRequest", str(allocation.pk),
            actor_id=user.pk, after={"project": str(project.pk), "amount": amount},
        )  # fmt: skip
        others = Membership.objects.filter(
            quartier_id=project.quartier_id, role=Membership.Role.TREASURER
        ).exclude(user=user)
        for membership in others:
            notifications.notify(
                membership.user_id,
                type="ALLOCATION_REQUESTED",
                title="Allocation à valider",
                body=(
                    f"{fcfa(amount)} FCFA du coffre vers « {project.title} » : "
                    "votre validation est attendue."
                ),
                data={"screen": "project", "slug": project.slug},
            )
    return allocation


def decide_allocation(
    user: User, allocation_id: UUID, *, approve: bool, action_token: str, key: UUID
) -> AllocationRequest:
    """RG-PRJ-04 — un second trésorier décide, confirmé par code SMS (jeton d'action). Validée :
    écriture coffre → projet et décision dans la même transaction."""
    from apps.users.services import require_action_token

    with transaction.atomic():
        allocation = (
            AllocationRequest.objects.select_for_update(of=("self",))
            .select_related("project__quartier")
            .filter(pk=allocation_id)
            .first()
        )
        if allocation is None:
            raise ApiError("NOT_FOUND", _("Cette allocation est introuvable."), 404)
        if allocation.decision_key == key:
            return allocation
        project = allocation.project
        _require_treasurer(user, project.quartier_id)
        if allocation.requested_by_id == user.pk:
            raise ApiError(
                "SELF_APPROVAL_FORBIDDEN",
                _("Un second trésorier doit décider de cette allocation."),
                403,
            )
        if allocation.status != AllocationRequest.Status.PENDING:
            raise ApiError(
                "ALLOCATION_ALREADY_DECIDED", _("Cette allocation a déjà été décidée."), 409
            )
        require_action_token(user, "ALLOCATION_DECISION", allocation.pk, action_token)
        if approve:
            if project.status not in OPEN_STATES:
                raise _wrong_state(_("Seul un projet en collecte ou en cours reçoit des fonds."))
            geo.ensure_expenses_allowed(project.quartier)
            try:
                ledger.record_transaction(
                    type=LedgerTransaction.Type.PROJECT_ALLOCATION,
                    description=f"Allocation au projet « {project.title[:180]} »",
                    movements=[
                        ledger.Movement(
                            account=_coffre(project.quartier), amount=-allocation.amount
                        ),
                        ledger.Movement(
                            account=_project_account(project), amount=allocation.amount
                        ),
                    ],
                    created_by_id=user.pk,
                )
            except ledger.InsufficientFunds:
                raise ApiError(
                    "INSUFFICIENT_FUNDS", _("Le coffre du quartier n’a pas assez de fonds."), 409
                ) from None
        allocation.status = (
            AllocationRequest.Status.APPROVED if approve else AllocationRequest.Status.REJECTED
        )
        allocation.approved_by = user
        allocation.decided_at = timezone.now()
        allocation.decision_key = key
        allocation.save(update_fields=["status", "approved_by", "decided_at", "decision_key"])
        audit.record(
            "allocation.decide", "projects.AllocationRequest", str(allocation.pk),
            actor_id=user.pk, after={"status": allocation.status},
        )  # fmt: skip
        notifications.notify(
            allocation.requested_by_id,
            type=f"ALLOCATION_{allocation.status}",
            title="Allocation validée" if approve else "Allocation refusée",
            body=f"{fcfa(allocation.amount)} FCFA pour « {project.title} ».",
            data={"screen": "project", "slug": project.slug},
        )
    return allocation


# --- Lecture publique (PRJ-03, TRA-01) --------------------------------------------------------


def visible(viewer: User | None, quartier_id: UUID) -> QuerySet[Project]:
    """Les brouillons ne sont visibles que de l'équipe du quartier (animateurs, trésoriers)."""
    queryset = Project.objects.filter(quartier_id=quartier_id, quartier__is_active=True)
    team = (Membership.Role.ANIMATOR, Membership.Role.TREASURER)
    if local_role(viewer, quartier_id) not in team:
        queryset = queryset.exclude(status=Project.Status.DRAFT)
    return queryset.select_related("quartier", "cover").order_by("-created_at", "-id")


def by_slug(slug: str, viewer: User | None) -> Project:
    project = (
        Project.objects.select_related("quartier", "cover", "created_by", "cancel_requested_by")
        .filter(slug=slug, quartier__is_active=True)
        .first()
    )
    team = (Membership.Role.ANIMATOR, Membership.Role.TREASURER)
    if project is None or (
        project.status == Project.Status.DRAFT
        and local_role(viewer, project.quartier_id) not in team
    ):
        raise ApiError("NOT_FOUND", _("Ce projet est introuvable."), 404)
    return project


def permissions(viewer: User | None, project: Project) -> Permissions:
    role = local_role(viewer, project.quartier_id)
    if viewer is None or role is None or not viewer.is_active:
        return Permissions()
    animator = role == Membership.Role.ANIMATOR
    treasurer = role == Membership.Role.TREASURER
    status = project.status
    pending_cancel = project.cancel_requested_at is not None and status in ACTIVE_STATES
    return Permissions(
        can_edit=animator and status == Project.Status.DRAFT,
        can_submit=animator and status == Project.Status.DRAFT,
        can_start=animator and status == Project.Status.FUNDRAISING,
        can_complete=animator and status == Project.Status.IN_PROGRESS,
        can_cancel=animator
        and status in (Project.Status.DRAFT, *ACTIVE_STATES)
        and not pending_cancel,
        can_confirm_cancel=treasurer and pending_cancel,
        can_request_allocation=treasurer and status in OPEN_STATES,
        can_upload_photos=animator and status in (Project.Status.DRAFT, *ACTIVE_STATES),
    )


def can_decide(viewer: User | None, allocation: AllocationRequest) -> bool:
    """RG-PRJ-04 — un trésorier du quartier, autre que le demandeur, sur une demande en attente."""
    return (
        viewer is not None
        and allocation.status == AllocationRequest.Status.PENDING
        and allocation.requested_by_id != viewer.pk
        and local_role(viewer, allocation.project.quartier_id) == Membership.Role.TREASURER
    )


def allocations(project: Project) -> QuerySet[AllocationRequest]:
    return project.allocations.select_related("requested_by", "approved_by").order_by("-created_at")


def authorize_upload(user: User, project: Project, purpose: str) -> None:
    """B16 — seul un animateur du quartier joint des photos à un projet encore ouvert."""
    _require_animator(user, project.quartier_id)
    if project.status not in (Project.Status.DRAFT, *ACTIVE_STATES):
        raise _wrong_state(_("Ce projet est clos : on n’y ajoute plus de photos."))
