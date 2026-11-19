"""B21 — données de démonstration (développement et recette uniquement, jamais en production).

Quartiers, habitants et numéros sont fictifs : les numéros utilisent le préfixe +227 00, non
attribué au Niger. Tout l'argent passe par le service du registre, comme en vrai : les soldes
restent cohérents et jamais négatifs. Le classement est calculé sur ces données avec les
indicateurs et la normalisation du § B9 ; l'algorithme définitif reste celui de l'étape 10.
"""

import math
import random
import uuid
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from django.contrib.contenttypes.models import ContentType
from django.contrib.gis.geos import MultiPolygon, Point, Polygon
from django.db import transaction
from django.db.models import Count, Model, Sum
from django.utils import timezone
from django.utils.text import slugify

from apps.communities.models import Follow, Membership, Vouch
from apps.events.models import Event, EventParticipant, EventReview
from apps.expenses.models import Expense, ExpenseApproval
from apps.geo.models import Commune, Quartier, Region
from apps.ledger.models import LedgerAccount
from apps.ledger.services import Movement, balance_of, open_account, record_transaction
from apps.ledger.services import system_account as get_system_account
from apps.notifications.models import Notification
from apps.parameters.models import Setting
from apps.payments.models import Donation, Payout
from apps.polls.models import Poll, PollOption, PollParticipation, PollVote
from apps.projects.models import AllocationRequest, BudgetItem, Project
from apps.ranking.models import PointEvent, QuartierScore, Season
from apps.reports.models import Report, ReportConfirmation
from apps.users.models import User

DEMO_SLUG_PREFIX = "demo-"
NIAMEY = ZoneInfo("Africa/Niamey")
NIAMEY_CENTER = (2.1098, 13.5137)  # longitude, latitude
MONTHS = [
    "Janvier", "Février", "Mars", "Avril", "Mai", "Juin",
    "Juillet", "Août", "Septembre", "Octobre", "Novembre", "Décembre",
]  # fmt: skip

QUARTIER_NAMES = [
    "Les Acacias", "Les Rôniers", "Bord du Fleuve", "Cité des Manguiers", "Les Baobabs",
    "Colline du Soleil", "Cité des Artisans", "Les Jardins", "Les Flamboyants", "Cité de l'Espoir",
    "Les Palmiers", "Quartier du Pont", "Les Dunes", "Cité Verte", "Les Neems",
    "Les Tamariniers", "Champ des Moringas", "Les Hirondelles", "Village des Potiers",
    "Les Karités",
]  # fmt: skip
FIRST_NAMES = [
    "Aïchatou", "Abdoulaye", "Amina", "Boubacar", "Fatouma", "Hamidou", "Hadiza", "Ibrahim",
    "Mariama", "Moussa", "Rahila", "Salamatou", "Seydou", "Zeinabou", "Adamou", "Balkissa",
    "Djibrilla", "Haoua", "Issa", "Kadidja", "Laouali", "Nafissa", "Oumarou", "Rakia",
    "Soumaïla", "Ramatou", "Yacouba", "Habsatou", "Sani", "Aminata",
]  # fmt: skip
LAST_NAMES = [
    "Abdou", "Adamou", "Boubacar", "Garba", "Hamani", "Harouna", "Idrissa", "Maïga", "Moussa",
    "Saley", "Seyni", "Souley", "Hassane", "Abarchi", "Ali", "Daouda", "Mounkaïla", "Zakari",
    "Amadou", "Soumana", "Halidou", "Yacouba",
]  # fmt: skip
REPORT_TEXTS = {
    Report.Category.DECHETS: "Tas d'ordures au coin de la rue, près de l'école.",
    Report.Category.CANIVEAU: "Caniveau bouché : l'eau stagne après la pluie.",
    Report.Category.ECLAIRAGE: "Lampadaire éteint depuis une semaine, la rue est sombre.",
    Report.Category.EAU: "Fuite à la borne-fontaine, l'eau coule en continu.",
    Report.Category.VOIRIE: "Nid-de-poule profond au milieu de la ruelle.",
    Report.Category.AUTRE: "Arbre tombé qui gêne le passage.",
}
PROJECT_IDEAS = [
    ("Poubelles pour la rue principale", Project.Category.SALUBRITE,
     [("Poubelle de rue", 10, 12_000), ("Pose et scellement", 1, 30_000)]),
    ("Éclairage solaire de la ruelle", Project.Category.ECLAIRAGE,
     [("Lampadaire solaire", 4, 45_000), ("Installation", 1, 20_000)]),
    ("Plantation d'arbres le long du fleuve", Project.Category.ESPACE_VERT,
     [("Jeune plant (neem, moringa)", 40, 1_500), ("Grillage de protection", 40, 1_000)]),
    ("Réparation de la borne-fontaine", Project.Category.EAU,
     [("Robinetterie", 2, 18_000), ("Main-d'œuvre", 1, 25_000)]),
    ("Brouettes et râteaux pour les séances", Project.Category.EQUIPEMENT,
     [("Brouette", 3, 28_000), ("Râteau", 10, 3_500), ("Pelle", 10, 4_000)]),
]  # fmt: skip
EVENT_TITLES = {
    Event.Type.SALUBRITE: "Grand nettoyage de la rue",
    Event.Type.PLANTATION: "Plantation d'arbres",
    Event.Type.REPARATION: "Réparation du caniveau",
    Event.Type.SENSIBILISATION: "Causerie sur le tri des déchets",
}


class DemoAlreadyLoaded(Exception):
    """Les données de démonstration sont déjà présentes : rien n'est recréé."""


@dataclass(frozen=True)
class DemoOptions:
    quartiers: int = 20
    users: int = 200
    seed: int = 2026


@dataclass
class _Quartier:
    model: Quartier
    coffre: LedgerAccount
    members: list[User] = field(default_factory=list)
    animator: User | None = None
    treasurers: list[User] = field(default_factory=list)
    projects: list[tuple[Project, LedgerAccount]] = field(default_factory=list)
    validated_events: list[Event] = field(default_factory=list)

    @property
    def is_open(self) -> bool:
        return self.model.state == Quartier.State.OPEN


def demo_loaded() -> bool:
    return Quartier.objects.filter(slug__startswith=DEMO_SLUG_PREFIX).exists()


def seed_demo(options: DemoOptions) -> dict[str, int]:
    """Crée le jeu de démonstration en une seule transaction et renvoie les volumes créés."""
    if demo_loaded():
        raise DemoAlreadyLoaded
    with transaction.atomic():
        _DemoBuilder(options).run()
    prefix = {"quartier__slug__startswith": DEMO_SLUG_PREFIX}
    return {
        "quartiers": Quartier.objects.filter(slug__startswith=DEMO_SLUG_PREFIX).count(),
        "utilisateurs": User.objects.filter(phone__startswith="+22700").count(),
        "adhésions": Membership.objects.filter(**prefix).count(),
        "dons": Donation.objects.filter(**prefix).count(),
        "séances": Event.objects.filter(**prefix).count(),
        "signalements": Report.objects.filter(**prefix).count(),
        "dépenses": Expense.objects.filter(**prefix).count(),
        "projets": Project.objects.filter(**prefix).count(),
    }


class _DemoBuilder:
    def __init__(self, options: DemoOptions) -> None:
        self.options = options
        self.rng = random.Random(options.seed)
        self.now = timezone.now()
        self.quartiers: list[_Quartier] = []
        self.users: list[User] = []
        self.points: list[PointEvent] = []
        self.content_types: dict[type[Model], ContentType] = {}
        self.donors = get_system_account(LedgerAccount.Type.EXTERNAL_DONORS)
        self.payees = get_system_account(LedgerAccount.Type.EXTERNAL_PAYEES)
        self.fees = get_system_account(LedgerAccount.Type.PAYMENT_FEES)
        self.platform = get_system_account(LedgerAccount.Type.PLATFORM)
        self.supplier_seq = 900_000

    def run(self) -> None:
        self._create_quartiers()
        self._create_users()
        self._create_memberships()
        self._create_projects()
        self._create_donations()
        self._create_allocations()
        self._create_expenses()
        self._create_polls()
        self._create_events()
        self._create_reports()
        self._create_notifications()
        PointEvent.objects.bulk_create(self.points)
        totals = PointEvent.objects.values("user").annotate(total=Sum("points"))
        for row in totals:
            User.objects.filter(pk=row["user"]).update(points=max(0, row["total"]))
        self._create_seasons()

    # Outils ---------------------------------------------------------------------------

    def _ago(self, days: float, hours: float = 0) -> datetime:
        return self.now - timedelta(days=days, hours=hours)

    def _near(self, center: Point, meters: float = 350) -> Point:
        # 1 degré ≈ 111 km ; un léger décalage autour du centre du quartier.
        delta = meters / 111_000
        return Point(
            center.x + self.rng.uniform(-delta, delta),
            center.y + self.rng.uniform(-delta, delta),
            srid=4326,
        )

    def _supplier_phone(self) -> str:
        self.supplier_seq += 1
        return f"+22700{self.supplier_seq:06d}"

    def _point(self, user: User, reason: str, points: int, target: Model, at: datetime) -> None:
        model = type(target)
        if model not in self.content_types:
            self.content_types[model] = ContentType.objects.get_for_model(model)
        self.points.append(
            PointEvent(
                user=user,
                points=points,
                reason=reason,
                target_type=self.content_types[model],
                target_id=target.pk,
                created_at=at,
            )
        )

    @staticmethod
    def _round(amount: float, step: int = 500) -> int:
        return max(step, int(amount // step) * step)

    # Référentiel et habitants -------------------------------------------------------------

    def _create_quartiers(self) -> None:
        region, _ = Region.objects.get_or_create(name="Niamey")
        communes = list(Commune.objects.filter(region=region).order_by("name"))
        if not communes:
            communes = [Commune.objects.create(region=region, name="Niamey I")]
        open_count = math.ceil(self.options.quartiers * 0.7)
        for index in range(self.options.quartiers):
            base = QUARTIER_NAMES[index % len(QUARTIER_NAMES)]
            name = base if index < len(QUARTIER_NAMES) else f"{base} {index // len(QUARTIER_NAMES)}"
            lon = NIAMEY_CENTER[0] + self.rng.uniform(-0.06, 0.06)
            lat = NIAMEY_CENTER[1] + self.rng.uniform(-0.05, 0.05)
            ring = [
                (lon + 0.004 * math.cos(math.pi * k / 3), lat + 0.004 * math.sin(math.pi * k / 3))
                for k in range(6)
            ]
            state = Quartier.State.OPEN if index < open_count else Quartier.State.CONSTITUTION
            frozen = index == 2
            quartier = Quartier.objects.create(
                commune=communes[index % len(communes)],
                name=name,
                slug=f"{DEMO_SLUG_PREFIX}{slugify(name)}",
                description="Quartier fictif de démonstration.",
                center=Point(lon, lat, srid=4326),
                boundary=MultiPolygon(Polygon([*ring, ring[0]], srid=4326), srid=4326),
                population_estimate=self.rng.randrange(3_000, 25_000, 100),
                state=state,
                is_frozen=frozen,
                frozen_reason="Démonstration : vérification en cours d'une dépense."
                if frozen
                else "",
                frozen_at=self._ago(2) if frozen else None,
                created_at=self._ago(160),
            )
            coffre = open_account(
                LedgerAccount.Type.QUARTIER_COFFRE, f"Coffre — {name}", quartier_id=quartier.pk
            )
            self.quartiers.append(_Quartier(model=quartier, coffre=coffre))

    def _create_users(self) -> None:
        locales = ["fr"] * 6 + ["ha"] * 3 + ["dje"] * 2
        for index in range(1, self.options.users + 1):
            user = User.objects.create_user(
                phone=f"+22700{index:06d}",
                full_name=f"{self.rng.choice(FIRST_NAMES)} {self.rng.choice(LAST_NAMES)}",
                locale=self.rng.choice(locales),
                platform_role=User.Role.MODERATOR if index <= 2 else User.Role.CITIZEN,
                date_joined=self._ago(self.rng.uniform(20, 150)),
            )
            self.users.append(user)

    def _create_memberships(self) -> None:
        # Les quartiers ouverts sont plus peuplés ; quelques habitants n'ont pas encore adhéré.
        weights = [4 if q.is_open else 1 for q in self.quartiers]
        residents = self.users[: int(len(self.users) * 0.92)]
        for user in residents:
            quartier = self.rng.choices(self.quartiers, weights)[0]
            quartier.members.append(user)
        for quartier in self.quartiers:
            # Un quartier ouvert a au moins 1 animateur et 2 trésoriers (RG-QRT-04).
            if quartier.is_open and len(quartier.members) < 3:
                quartier.model.state = Quartier.State.CONSTITUTION
                quartier.model.save(update_fields=["state"])
            for position, user in enumerate(quartier.members):
                role = Membership.Role.MEMBER
                if quartier.is_open and position == 0:
                    role = Membership.Role.ANIMATOR
                    quartier.animator = user
                elif (
                    quartier.is_open
                    and position in (1, 2, 3)
                    and position < 3 + (len(quartier.members) > 14)
                ):
                    role = Membership.Role.TREASURER
                    quartier.treasurers.append(user)
                verified = self.rng.choices(
                    [
                        Membership.Verification.GPS,
                        Membership.Verification.VOUCHES,
                        Membership.Verification.MODERATOR,
                        Membership.Verification.NONE,
                    ],
                    [60, 15, 5, 20],
                )[0]
                if role != Membership.Role.MEMBER:
                    verified = Membership.Verification.MODERATOR
                joined = user.date_joined + timedelta(hours=self.rng.uniform(1, 48))
                Membership.objects.create(
                    user=user,
                    quartier=quartier.model,
                    role=role,
                    role_until=(self.now + timedelta(days=365)).date()
                    if role != "MEMBER"
                    else None,
                    verified_by=verified,
                    verified_at=joined + timedelta(days=1)
                    if verified != Membership.Verification.NONE
                    else None,
                    joined_at=joined,
                )
                if verified == Membership.Verification.VOUCHES:
                    vouchers = [m for m in quartier.members[:position] if m != user][:2]
                    for voucher in vouchers:
                        Vouch.objects.create(
                            voucher=voucher,
                            vouchee=user,
                            quartier=quartier.model,
                            created_at=joined,
                        )
                        self._point(voucher, PointEvent.Reason.VOUCH, 10, user, joined)
        # La diaspora et les voisins suivent des quartiers sans y habiter.
        for user in self.rng.sample(self.users, min(40, len(self.users))):
            followed = self.rng.choice(self.quartiers).model
            Follow.objects.get_or_create(user=user, quartier=followed)

    # Argent ------------------------------------------------------------------------------

    def _create_projects(self) -> None:
        statuses = [
            Project.Status.FUNDRAISING,
            Project.Status.IN_PROGRESS,
            Project.Status.COMPLETED,
            Project.Status.DRAFT,
            Project.Status.VOTING,
        ]
        for index, quartier in enumerate(q for q in self.quartiers if q.is_open and q.animator):
            title, category, items = PROJECT_IDEAS[index % len(PROJECT_IDEAS)]
            status = statuses[index % len(statuses)]
            project = Project.objects.create(
                quartier=quartier.model,
                title=title,
                slug=f"{DEMO_SLUG_PREFIX}{slugify(quartier.model.name)}-{slugify(title)}"[:160],
                description=f"Projet de démonstration du quartier {quartier.model.name}.",
                category=category,
                goal_amount=sum(quantity * price for _, quantity, price in items),
                status=status,
                created_by=quartier.animator or quartier.members[0],
                start_date=(self.now - timedelta(days=30)).date(),
                end_date=(self.now + timedelta(days=60)).date(),
                completed_at=self._ago(5) if status == Project.Status.COMPLETED else None,
                created_at=self._ago(45),
            )
            BudgetItem.objects.bulk_create(
                BudgetItem(project=project, label=label, quantity=quantity, unit_price=price)
                for label, quantity, price in items
            )
            if status != Project.Status.DRAFT:
                account = open_account(
                    LedgerAccount.Type.PROJECT, f"Projet — {title}", project_id=project.pk
                )
                quartier.projects.append((project, account))

    def _create_donations(self) -> None:
        amounts = [500, 1_000, 2_000, 2_500, 5_000, 5_000, 10_000, 15_000, 25_000, 50_000]
        methods = ["AIRTEL_MONEY", "MOOV_MONEY", "ZAMANI_CASH"]
        donated_days: set[tuple[object, date]] = set()
        for quartier in (q for q in self.quartiers if q.is_open):
            for _ in range(self.rng.randint(8, 18)):
                donor = self.rng.choice(quartier.members) if self.rng.random() < 0.8 else None
                fundraising = [
                    (p, a) for p, a in quartier.projects if p.status == Project.Status.FUNDRAISING
                ]
                target = (
                    self.rng.choice(fundraising)
                    if fundraising and self.rng.random() < 0.3
                    else None
                )
                amount = self.rng.choice(amounts)
                fee = (amount * 15 + 999) // 1000
                cover = self.rng.random() < 0.5
                tip = self.rng.choice([0, 0, 0, 200, 500])
                status = self.rng.choices(
                    [Donation.Status.SUCCEEDED, Donation.Status.PENDING, Donation.Status.FAILED,
                     Donation.Status.EXPIRED],
                    [85, 5, 6, 4],
                )[0]  # fmt: skip
                created = self._ago(self.rng.uniform(0.2, 58))
                donation = Donation.objects.create(
                    donor=donor,
                    donor_name="" if donor else "Ami de la diaspora",
                    donor_phone=donor.phone if donor else "",
                    is_anonymous=self.rng.random() < 0.2,
                    quartier=quartier.model,
                    project=target[0] if target else None,
                    amount=amount,
                    fee_amount=fee,
                    cover_fees=cover,
                    platform_tip=tip,
                    total_charged=amount + (fee if cover else 0) + tip,
                    method=self.rng.choice(methods),
                    provider="mock",
                    provider_ref=None if status == "PENDING" else f"DEMO-{uuid.uuid4().hex[:16]}",
                    idempotency_key=uuid.uuid4(),
                    status=status,
                    created_at=created,
                    confirmed_at=created + timedelta(minutes=2) if status == "SUCCEEDED" else None,
                )
                if status != Donation.Status.SUCCEEDED:
                    continue
                self._record_donation(donation, target[1] if target else quartier.coffre)
                if donor and (donor.pk, created.date()) not in donated_days:
                    donated_days.add((donor.pk, created.date()))
                    self._point(donor, PointEvent.Reason.DONATION, 10, donation, created)

    def _record_donation(self, donation: Donation, account: LedgerAccount) -> None:
        """Écritures types du § B5 : don, frais (couverts ou non), contribution à la plateforme."""
        fee = donation.fee_amount
        label = f"Don {donation.short_ref}"
        if donation.cover_fees:
            movements = [
                Movement(self.donors, -(donation.amount + fee)),
                Movement(account, donation.amount),
                Movement(self.fees, fee),
            ]
            record_transaction(
                type="DONATION", description=label, movements=movements, donation_id=donation.pk
            )
        else:
            record_transaction(
                type="DONATION",
                description=label,
                movements=[
                    Movement(self.donors, -donation.amount),
                    Movement(account, donation.amount),
                ],
                donation_id=donation.pk,
            )
            record_transaction(
                type="PAYMENT_FEE",
                description=f"Frais du don {donation.short_ref}",
                movements=[Movement(account, -fee), Movement(self.fees, fee)],
                donation_id=donation.pk,
            )
        if donation.platform_tip:
            record_transaction(
                type="PLATFORM_CONTRIBUTION",
                description=f"Contribution du don {donation.short_ref}",
                movements=[
                    Movement(self.donors, -donation.platform_tip),
                    Movement(self.platform, donation.platform_tip),
                ],
                donation_id=donation.pk,
            )

    def _create_allocations(self) -> None:
        for quartier in self.quartiers:
            for project, account in quartier.projects:
                if project.status not in ("IN_PROGRESS", "COMPLETED", "FUNDRAISING"):
                    continue
                available = balance_of(quartier.coffre)
                amount = self._round(min(available * 0.4, project.goal_amount * 0.6))
                if not quartier.treasurers or available < amount or amount < 1_000:
                    continue
                decided = self._ago(20)
                AllocationRequest.objects.create(
                    project=project,
                    amount=amount,
                    requested_by=quartier.animator or quartier.members[0],
                    approved_by=quartier.treasurers[0],
                    status=AllocationRequest.Status.APPROVED,
                    created_at=decided - timedelta(days=2),
                    decided_at=decided,
                )
                record_transaction(
                    type="PROJECT_ALLOCATION",
                    description=f"Allocation au projet « {project.title} »",
                    movements=[Movement(quartier.coffre, -amount), Movement(account, amount)],
                    created_by_id=quartier.treasurers[0].pk,
                )

    def _create_expenses(self) -> None:
        cycle = [
            Expense.Status.PAID, Expense.Status.JUSTIFIED, Expense.Status.PENDING_APPROVAL,
            Expense.Status.APPROVED, Expense.Status.REJECTED, Expense.Status.EXPIRED,
            Expense.Status.FLAGGED,
        ]  # fmt: skip
        purposes = [
            ("Achat de sacs-poubelle et de gants", "Quincaillerie du marché"),
            ("Location d'une charrette pour évacuer les déchets", "Transport Garba"),
            ("Réparation du lampadaire de la place", "Électricité Saley"),
            ("Achat de plants et de grillage", "Pépinière du fleuve"),
        ]
        step = 0
        for quartier in self.quartiers:
            if not quartier.is_open or len(quartier.treasurers) < 2 or not quartier.animator:
                continue
            for _ in range(3):
                status = cycle[step % len(cycle)]
                purpose, supplier = purposes[step % len(purposes)]
                step += 1
                account = quartier.coffre
                project = None
                running = [(p, a) for p, a in quartier.projects if p.status == "IN_PROGRESS"]
                if running and self.rng.random() < 0.4:
                    project, account = running[0]
                pays = status in ("PAID", "JUSTIFIED", "FLAGGED")
                # Sous le seuil de vote (100 000 FCFA) : les votes de dépense sont à l'étape 11.
                amount = (
                    self._round(min(balance_of(account) * 0.3, 90_000))
                    if pays
                    else self.rng.choice([5_000, 12_500, 20_000, 35_000])
                )
                if pays and balance_of(account) < amount:
                    continue
                cash = self.rng.random() < 0.25 and amount <= 50_000
                created = self._ago(9 if status == "EXPIRED" else self.rng.uniform(10, 30))
                expense = Expense.objects.create(
                    quartier=quartier.model,
                    project=project,
                    requested_by=quartier.animator,
                    amount=amount,
                    purpose=purpose,
                    supplier_name=supplier,
                    supplier_phone="" if cash else self._supplier_phone(),
                    payout_method="CASH_WITHDRAWAL" if cash else "MOBILE_MONEY",
                    cash_reason="Le fournisseur n'a pas de compte mobile money." if cash else "",
                    status=status,
                    created_at=created,
                )
                self._approve(expense, quartier, status, created)

    def _approve(
        self, expense: Expense, quartier: _Quartier, status: str, created: datetime
    ) -> None:
        approvers = quartier.treasurers[:2]
        if status == Expense.Status.REJECTED:
            ExpenseApproval.objects.create(
                expense=expense,
                approver=approvers[0],
                decision="REJECT",
                comment="Le devis ne correspond pas au matériel demandé.",
                created_at=created + timedelta(hours=5),
            )
            return
        if status == Expense.Status.EXPIRED:
            return
        count = 1 if status == Expense.Status.PENDING_APPROVAL else 2
        for offset, approver in enumerate(approvers[:count]):
            ExpenseApproval.objects.create(
                expense=expense,
                approver=approver,
                decision="APPROVE",
                created_at=created + timedelta(hours=3 + offset),
            )
        if status == Expense.Status.PENDING_APPROVAL:
            return
        expense.approved_at = created + timedelta(hours=4)
        if status != Expense.Status.APPROVED:
            paid = created + timedelta(days=1)
            expense.paid_at = paid
            expense.justification_due_at = paid + timedelta(days=7)
            if status == Expense.Status.JUSTIFIED:
                expense.justified_at = paid + timedelta(days=3)
            if status == Expense.Status.FLAGGED:
                expense.flagged_at = paid + timedelta(days=7)
            if expense.payout_method == Expense.PayoutMethod.MOBILE_MONEY:
                Payout.objects.create(
                    expense=expense,
                    amount=expense.amount,
                    method="AIRTEL_MONEY",
                    phone=expense.supplier_phone,
                    provider="mock",
                    provider_ref=f"DEMO-PAY-{uuid.uuid4().hex[:12]}",
                    status=Payout.Status.SUCCEEDED,
                    attempts=1,
                    created_at=paid,
                    completed_at=paid + timedelta(minutes=1),
                )
            account = (
                LedgerAccount.objects.get(type="PROJECT", project=expense.project)
                if expense.project
                else quartier.coffre
            )
            record_transaction(
                type="EXPENSE_PAYOUT",
                description=f"Paiement : {expense.purpose}",
                movements=[
                    Movement(account, -expense.amount),
                    Movement(self.payees, expense.amount),
                ],
                expense_id=expense.pk,
                created_by_id=approvers[0].pk,
            )
        expense.save()

    # Vie du quartier -----------------------------------------------------------------------

    def _create_polls(self) -> None:
        for quartier in self.quartiers:
            for project, _ in quartier.projects:
                if project.status not in ("VOTING", "COMPLETED"):
                    continue
                closed = project.status == "COMPLETED"
                verified = [
                    m
                    for m in quartier.members
                    if m.membership.verified_by != Membership.Verification.NONE
                ]
                opens = self._ago(40 if closed else 1)
                poll = Poll.objects.create(
                    quartier=quartier.model,
                    kind=Poll.Kind.PROJECT,
                    question=f"Approuvez-vous le projet « {project.title} » ?",
                    project=project,
                    status=Poll.Status.CLOSED if closed else Poll.Status.OPEN,
                    opens_at=opens,
                    closes_at=opens + timedelta(hours=48),
                    eligible_count=len(verified),
                    quorum_required=max(5, math.ceil(len(verified) * 0.1)),
                    result=Poll.Result.APPROVED if closed else "",
                    created_by=quartier.animator or quartier.members[0],
                    created_at=opens,
                )
                yes = PollOption.objects.create(poll=poll, label="Pour")
                no = PollOption.objects.create(poll=poll, label="Contre")
                voters = self.rng.sample(verified, k=min(len(verified), max(5, len(verified) // 2)))
                # Participations et bulletins sont créés séparément, dans un ordre différent.
                for voter in voters:
                    PollParticipation.objects.create(poll=poll, voter=voter, voted_on=opens.date())
                    self._point(voter, PointEvent.Reason.VOTE, 2, poll, opens)
                choices = [yes if self.rng.random() < 0.75 else no for _ in voters]
                self.rng.shuffle(choices)
                PollVote.objects.bulk_create(PollVote(poll=poll, option=c) for c in choices)

    def _create_events(self) -> None:
        reviewers = [u for u in self.users if u.platform_role == User.Role.CITIZEN]
        for quartier in self.quartiers:
            if not quartier.is_open or not quartier.animator or len(quartier.members) < 4:
                continue
            plan = [
                (Event.Status.VALIDATED, -self.rng.uniform(5, 50)),
                (Event.Status.VALIDATED, -self.rng.uniform(5, 50)),
                (Event.Status.DONE, -self.rng.uniform(1, 3)),
                (Event.Status.PLANNED, self.rng.uniform(2, 12)),
            ]
            if self.rng.random() < 0.3:
                plan.append((Event.Status.CANCELLED, self.rng.uniform(3, 9)))
            for status, offset_days in plan:
                kind = self.rng.choice(list(EVENT_TITLES))
                starts = self.now + timedelta(days=offset_days)
                starts = starts.replace(hour=7, minute=0, second=0, microsecond=0)
                event = Event.objects.create(
                    quartier=quartier.model,
                    type=kind,
                    title=EVENT_TITLES[kind],
                    description="Séance de démonstration. Apportez gants et bonne humeur.",
                    address="Place du marché",
                    location=self._near(quartier.model.center or Point(*NIAMEY_CENTER, srid=4326)),
                    starts_at=starts,
                    ends_at=starts + timedelta(hours=self.rng.choice([2, 3])),
                    max_participants=40,
                    equipment="Balais, râteaux, sacs-poubelle",
                    status=status,
                    counts_for_ranking=status != Event.Status.CANCELLED,
                    created_by=quartier.animator,
                    closed_at=starts + timedelta(hours=3)
                    if status in ("DONE", "VALIDATED")
                    else None,
                    validated_at=starts + timedelta(days=1) if status == "VALIDATED" else None,
                    created_at=starts - timedelta(days=4),
                )
                self._add_participants(event, quartier, status)
                if status in ("VALIDATED", "DONE"):
                    self._add_reviews(event, quartier, reviewers, validated=status == "VALIDATED")
                if status == Event.Status.VALIDATED:
                    quartier.validated_events.append(event)

    def _add_participants(self, event: Event, quartier: _Quartier, status: str) -> None:
        if status == Event.Status.CANCELLED:
            return
        count = self.rng.randint(min(5, len(quartier.members)), min(18, len(quartier.members)))
        center = event.location
        for user in self.rng.sample(quartier.members, count):
            registered = event.created_at + timedelta(hours=self.rng.uniform(1, 60))
            attended = status in ("VALIDATED", "DONE") and self.rng.random() < 0.85
            checked = event.starts_at + timedelta(minutes=self.rng.uniform(0, 40))
            EventParticipant.objects.create(
                event=event,
                user=user,
                registered_at=registered,
                checked_in_at=checked if attended else None,
                checkin_location=self._near(center, 120) if attended else None,
                counts_for_score=user.date_joined < event.starts_at - timedelta(hours=24),
            )
            self._point(user, PointEvent.Reason.EVENT_REGISTRATION, 5, event, registered)
            if status == Event.Status.VALIDATED and attended:
                self._point(user, PointEvent.Reason.EVENT_ATTENDANCE, 20, event, checked)
            elif status == Event.Status.VALIDATED:
                self._point(user, PointEvent.Reason.EVENT_NO_SHOW, -5, event, checked)

    def _add_reviews(
        self, event: Event, quartier: _Quartier, reviewers: list[User], validated: bool
    ) -> None:
        outsiders = [u for u in reviewers if u not in quartier.members]
        for reviewer in self.rng.sample(outsiders, k=min(len(outsiders), 2 if validated else 1)):
            claimed = event.ends_at + timedelta(hours=2)
            EventReview.objects.create(
                event=event,
                reviewer=reviewer,
                claimed_at=claimed,
                submitted_at=claimed + timedelta(hours=3) if validated else None,
                is_valid=True if validated else None,
                cleanliness_score=self.rng.randint(3, 5) if validated else None,
                comment="Photos avant et après convaincantes." if validated else "",
            )
            if validated:
                self._point(reviewer, PointEvent.Reason.EVENT_REVIEW, 5, event, claimed)

    def _create_reports(self) -> None:
        statuses = [
            Report.Status.OPEN, Report.Status.CONFIRMED, Report.Status.RESOLVED,
            Report.Status.RESOLVED, Report.Status.IN_PROGRESS, Report.Status.REJECTED,
        ]  # fmt: skip
        for quartier in self.quartiers:
            if len(quartier.members) < 4:
                continue
            first: Report | None = None
            center = quartier.model.center or Point(*NIAMEY_CENTER, srid=4326)
            for index in range(self.rng.randint(2, 6)):
                category = self.rng.choice(list(REPORT_TEXTS))
                status = statuses[index % len(statuses)]
                author = self.rng.choice(quartier.members)
                created = self._ago(self.rng.uniform(1, 40))
                resolved = status == Report.Status.RESOLVED
                report = Report.objects.create(
                    quartier=quartier.model,
                    author=author,
                    category=category,
                    description=REPORT_TEXTS[category],
                    location=self._near(center, 500),
                    status=status,
                    resolved_by_event=self.rng.choice(quartier.validated_events)
                    if resolved and quartier.validated_events
                    else None,
                    resolved_by=quartier.animator if resolved else None,
                    resolved_at=created + timedelta(days=self.rng.uniform(2, 9))
                    if resolved
                    else None,
                    rejected_reason="Photo sans rapport avec le quartier."
                    if status == Report.Status.REJECTED
                    else "",
                    created_at=created,
                )
                confirmed = status in ("CONFIRMED", "RESOLVED", "IN_PROGRESS")
                others = [m for m in quartier.members if m != author]
                for user in self.rng.sample(others, k=min(len(others), 3 if confirmed else 1)):
                    ReportConfirmation.objects.create(report=report, user=user, created_at=created)
                    if confirmed:
                        self._point(user, PointEvent.Reason.REPORT_CONFIRMATION, 2, report, created)
                report.confirmations_count = report.confirmations.count()
                report.save(update_fields=["confirmations_count"])
                if confirmed:
                    self._point(author, PointEvent.Reason.REPORT_CONFIRMED, 10, report, created)
                if resolved and report.resolved_at:
                    self._point(
                        author, PointEvent.Reason.REPORT_RESOLVED, 15, report, report.resolved_at
                    )
                if first is None:
                    first = report
            if first is not None and len(quartier.members) > 6:
                Report.objects.create(
                    quartier=quartier.model,
                    author=self.rng.choice(quartier.members),
                    category=first.category,
                    description=first.description,
                    location=first.location,
                    status=Report.Status.DUPLICATE,
                    duplicate_of=first,
                    created_at=first.created_at + timedelta(hours=6),
                )

    def _create_notifications(self) -> None:
        for quartier in self.quartiers:
            for user in quartier.members[:3]:
                Notification.objects.create(
                    user=user,
                    type="WELCOME",
                    title="Bienvenue dans votre quartier",
                    body=f"Vous avez rejoint {quartier.model.name}. Voyez les prochaines séances.",
                    data={"screen": "quartier", "slug": quartier.model.slug},
                    created_at=user.membership.joined_at,
                )

    # Classement ------------------------------------------------------------------------------

    def _create_seasons(self) -> None:
        local = self.now.astimezone(NIAMEY)
        start = local.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        end = (start + timedelta(days=32)).replace(day=1)
        previous_start = (start - timedelta(days=1)).replace(day=1)
        previous = Season.objects.create(
            name=f"{MONTHS[previous_start.month - 1]} {previous_start.year}",
            starts_at=previous_start,
            ends_at=start,
            status=Season.Status.CLOSED,
            closed_at=start + timedelta(minutes=30),
        )
        current = Season.objects.create(
            name=f"{MONTHS[start.month - 1]} {start.year}", starts_at=start, ends_at=end
        )
        weights = Setting.objects.get(key="ranking.weights").value
        minimum = int(Setting.objects.get(key="ranking.min_members").value)
        previous_totals = self._score_season(previous, weights, minimum, final=True, prior={})
        self._score_season(current, weights, minimum, final=False, prior=previous_totals)

    def _score_season(
        self,
        season: Season,
        weights: dict[str, int],
        minimum: int,
        final: bool,
        prior: dict[object, Decimal],
    ) -> dict[object, Decimal]:
        raw: dict[object, dict[str, float]] = {}
        window = {"starts_at__gte": season.starts_at, "starts_at__lt": season.ends_at}
        for quartier in self.quartiers:
            members = max(1, len(quartier.members))
            events = Event.objects.filter(
                quartier=quartier.model, status="VALIDATED", counts_for_ranking=True, **window
            )
            present = (
                EventParticipant.objects.filter(
                    event__in=events, checked_in_at__isnull=False, counts_for_score=True
                )
                .values("user")
                .distinct()
                .count()
            )
            scores = EventReview.objects.filter(event__in=events, cleanliness_score__isnull=False)
            mean = scores.aggregate(total=Sum("cleanliness_score"), n=Count("id"))
            reports = Report.objects.filter(
                quartier=quartier.model,
                created_at__gte=season.starts_at,
                created_at__lt=season.ends_at,
            )
            confirmed = reports.filter(status__in=["CONFIRMED", "IN_PROGRESS", "RESOLVED"]).count()
            donors = (
                Donation.objects.filter(
                    quartier=quartier.model,
                    status="SUCCEEDED",
                    created_at__gte=season.starts_at,
                    created_at__lt=season.ends_at,
                )
                .exclude(donor_phone="")
                .values("donor_phone")
                .distinct()
                .count()
            )
            raw[quartier.model.pk] = {
                "activity": float(min(events.count(), 8)),
                "participation": present / members,
                "cleanliness": (mean["total"] or 0) / mean["n"] if mean["n"] else 0.0,
                "resolution": reports.filter(status="RESOLVED").count() / confirmed
                if confirmed
                else 0.0,
                "mobilization": donors / members,
            }
        eligible = [q for q in self.quartiers if len(q.members) >= minimum]
        totals: dict[object, Decimal] = {}
        percentiles: dict[object, dict[str, Decimal]] = {}
        for code in ("activity", "participation", "cleanliness", "resolution", "mobilization"):
            values = [raw[q.model.pk][code] for q in eligible]
            for quartier in eligible:
                value = raw[quartier.model.pk][code]
                below = sum(1 for v in values if v < value)
                ties = sum(1 for v in values if v == value)
                percentile = (
                    100.0
                    if len(values) == 1
                    else (below + 0.5 * (ties - 1)) / (len(values) - 1) * 100
                )
                percentiles.setdefault(quartier.model.pk, {})[code] = Decimal(f"{percentile:.2f}")
        for quartier in eligible:
            p = percentiles[quartier.model.pk]
            totals[quartier.model.pk] = Decimal(
                f"{sum(float(p[c]) * weights[c] / 100 for c in p) * 10:.2f}"
            )
        ranked = sorted(eligible, key=lambda q: totals[q.model.pk], reverse=True)
        by_commune: dict[object, int] = defaultdict(int)
        progress = {
            q.model.pk: totals[q.model.pk] - prior[q.model.pk]
            for q in eligible
            if q.model.pk in prior
        }
        progress_rank = {
            pk: rank
            for rank, pk in enumerate(
                sorted(progress, key=lambda pk: progress[pk], reverse=True), 1
            )
        }
        rank_of = {q.model.pk: rank for rank, q in enumerate(ranked, 1)}
        for quartier in sorted(self.quartiers, key=lambda q: rank_of.get(q.model.pk, 10_000)):
            pk = quartier.model.pk
            indicators = raw[pk]
            is_eligible = pk in totals
            if is_eligible:
                by_commune[quartier.model.commune_id] += 1
            QuartierScore.objects.create(
                season=season,
                quartier=quartier.model,
                eligible=is_eligible,
                activity_raw=Decimal(f"{indicators['activity']:.2f}"),
                participation_raw=Decimal(f"{indicators['participation']:.4f}"),
                cleanliness_raw=Decimal(f"{indicators['cleanliness']:.2f}"),
                resolution_raw=Decimal(f"{indicators['resolution']:.4f}"),
                mobilization_raw=Decimal(f"{indicators['mobilization']:.4f}"),
                total=totals.get(pk, Decimal("0")),
                progression=progress.get(pk),
                rank_national=rank_of.get(pk),
                rank_commune=by_commune[quartier.model.commune_id] if is_eligible else None,
                rank_progression=progress_rank.get(pk),
                is_final=final,
                computed_at=season.ends_at if final else self.now,
                **{code: value for code, value in percentiles.get(pk, {}).items()},
            )
        return totals
