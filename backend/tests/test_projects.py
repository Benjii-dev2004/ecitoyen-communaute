"""A8.5 — projets : budget, cycle de vie, allocations, clôture, annulation (CA-PRJ-01 et 02)."""

from datetime import timedelta
from typing import Any
from uuid import uuid4

import pytest
from django.contrib.gis.geos import Point
from django.db import transaction
from django.test import Client
from django.utils import timezone

from apps.communities.models import Membership
from apps.geo.models import Commune, Quartier
from apps.ledger.models import LedgerAccount, LedgerTransaction
from apps.ledger.services import (
    Movement,
    balance_of,
    open_account,
    record_transaction,
    system_account,
)
from apps.notifications.models import Notification, SmsMessage
from apps.payments.models import Donation
from apps.projects import services
from apps.projects.models import AllocationRequest, Project
from apps.uploads.storage import MemoryMediaStorage
from apps.users import tokens
from apps.users.models import User
from tests.test_donations import bearer, code
from tests.test_media import picture, send

pytestmark = pytest.mark.django_db
JSON = "application/json"


@pytest.fixture(autouse=True)
def _immediate(eager_celery: None, monkeypatch: pytest.MonkeyPatch) -> None:
    """Tâches et réactions « après validation » exécutées aussitôt dans le test."""
    monkeypatch.setattr(transaction, "on_commit", lambda func, using=None, robust=False: func())


class Team:
    def __init__(self, name: str = "Lazaret", state: str = Quartier.State.OPEN) -> None:
        slug = name.lower()
        self.quartier = Quartier.objects.create(
            commune=Commune.objects.get(name="Niamey III"), name=name, slug=slug,
            center=Point(2.075, 13.535, srid=4326), state=state,
        )  # fmt: skip
        self.coffre = open_account(
            "QUARTIER_COFFRE", f"Coffre — {name}", quartier_id=self.quartier.pk
        )
        prefix = 10 if name == "Lazaret" else 20
        self.animator = self._person(prefix + 1, "Ibrahim Garba", Membership.Role.ANIMATOR)
        self.treasurer = self._person(prefix + 2, "Fati Hamani", Membership.Role.TREASURER)
        self.second = self._person(prefix + 3, "Moussa Ali", Membership.Role.TREASURER)
        self.member = self._person(prefix + 4, "Awa Issa", Membership.Role.MEMBER)

    def _person(self, number: int, name: str, role: str) -> User:
        user = User.objects.create_user(f"+227900000{number:02d}", full_name=name)
        Membership.objects.create(user=user, quartier=self.quartier, role=role)
        return user

    def fund(self, amount: int) -> None:
        donors = system_account("EXTERNAL_DONORS")
        record_transaction(
            type="DONATION", description="Don de test",
            movements=[Movement(donors, -amount), Movement(self.coffre, amount)],
        )  # fmt: skip


BUDGET = [
    {"label": "Poubelles de 100 L", "quantity": 4, "unitPrice": 7_500},
    {"label": "Transport", "quantity": 1, "unitPrice": 5_000},
]


def create(client: Client, user: User, **body: Any) -> Any:
    payload = {
        "title": "Poubelles pour la rue principale",
        "category": "SALUBRITE",
        "description": "Quatre poubelles le long de la rue.",
        "budget": BUDGET,
        **body,
    }
    return client.post("/api/v1/projects", payload, content_type=JSON, headers=bearer(user))


def act(
    client: Client, user: User | None, path: str, body: Any = None, key: str | None = None
) -> Any:
    headers = bearer(user) if user else {}
    if key is not None:
        headers["Idempotency-Key"] = key
    return client.post(f"/api/v1{path}", body or {}, content_type=JSON, headers=headers)


def fundraising(client: Client, team: Team) -> dict[str, Any]:
    project: dict[str, Any] = create(client, team.animator).json()
    submitted = act(client, team.animator, f"/projects/{project['id']}/submit")
    assert submitted.json()["status"] == "FUNDRAISING"
    return project


def action_token(user: User, allocation_id: str) -> str:
    return tokens.issue_action_token(user.id, f"ALLOCATION_DECISION:{allocation_id}")


def project_account(project_id: str) -> LedgerAccount:
    return LedgerAccount.objects.get(type="PROJECT", project_id=project_id)


# Brouillon et objectif (PRJ-01, CA-PRJ-01) ----------------------------------------------------


def test_ca_prj_01_budget_line_change_updates_the_goal(client: Client) -> None:
    team = Team()
    created = create(client, team.animator)
    assert created.status_code == 201
    body = created.json()
    assert body["status"] == "DRAFT" and body["goalAmount"] == 35_000
    assert [line["total"] for line in body["budget"]] == [30_000, 5_000]
    assert body["slug"] == "poubelles-pour-la-rue-principale"
    assert body["createdBy"] == "Ibrahim Garba" and body["permissions"]["canSubmit"]
    changed = client.patch(
        f"/api/v1/projects/{body['id']}",
        {"budget": [{**BUDGET[0], "quantity": 6}, BUDGET[1]], "title": "Six poubelles"},
        content_type=JSON,
        headers=bearer(team.animator),
    )
    assert changed.status_code == 200
    assert changed.json()["goalAmount"] == 50_000 and changed.json()["title"] == "Six poubelles"
    assert Project.objects.get(pk=body["id"]).goal_amount == 50_000
    # Même titre : adresse courte distincte.
    assert create(client, team.animator).json()["slug"] == "poubelles-pour-la-rue-principale-2"


def test_prj_01_rights_and_validation(client: Client) -> None:
    team, other = Team(), Team("Yantala")
    assert create(client, team.member).status_code == 403
    assert create(client, team.treasurer).status_code == 403
    assert client.post("/api/v1/projects", {}, content_type=JSON).status_code == 401
    outsider = User.objects.create_user("+22790000099", full_name="Sans quartier")
    assert create(client, outsider).status_code == 403
    assert create(client, team.animator, budget=[]).status_code == 422
    dated = create(client, team.animator, startDate="2026-12-10", endDate="2026-12-01")
    assert code(dated) == "VALIDATION_ERROR"
    project = create(client, team.animator).json()
    patch = client.patch(
        f"/api/v1/projects/{project['id']}", {"title": "Piratage"}, content_type=JSON,
        headers=bearer(other.animator),
    )  # fmt: skip
    assert patch.status_code == 403
    unknown = client.patch("/api/v1/projects/pas-un-identifiant", {}, content_type=JSON,
                           headers=bearer(team.animator))  # fmt: skip
    assert unknown.status_code == 404
    # Mandat échu : l'animateur redevient simple membre (RG-ROL-03).
    Membership.objects.filter(user=team.animator).update(
        role_until=timezone.localdate() - timedelta(days=1)
    )
    assert create(client, team.animator).status_code == 403


def test_prj_03_drafts_are_private_and_progress_is_public(client: Client) -> None:
    team = Team()
    draft = create(client, team.animator).json()
    listing = f"/api/v1/quartiers/{team.quartier.id}/projects"
    assert client.get(listing).json()["items"] == []
    assert client.get(f"/api/v1/projects/{draft['slug']}").status_code == 404
    assert (
        client.get(f"/api/v1/projects/{draft['slug']}", headers=bearer(team.treasurer)).status_code
        == 200
    )
    assert len(client.get(listing, headers=bearer(team.second)).json()["items"]) == 1
    act(client, team.animator, f"/projects/{draft['id']}/submit")
    public = client.get(f"/api/v1/projects/{draft['slug']}").json()
    assert public["status"] == "FUNDRAISING" and public["collected"] == 0
    assert public["permissions"] == {key: False for key in public["permissions"]}
    page = client.get(listing, {"limit": 1}).json()
    assert page["items"][0]["slug"] == draft["slug"] and page["nextCursor"] is None
    assert client.get(f"/api/v1/quartiers/{uuid4()}/projects").status_code == 404


# Cycle de vie (PRJ-02, RG-PRJ-02, RG-PRJ-03) --------------------------------------------------


def test_rg_prj_02_03_submission_rules(client: Client) -> None:
    team = Team()
    big = create(
        client, team.animator, budget=[{"label": "Lampadaires", "quantity": 5, "unitPrice": 20_000}]
    )
    voted = act(client, team.animator, f"/projects/{big.json()['id']}/submit")
    assert voted.json()["status"] == "VOTING"  # 100 000 FCFA : vote obligatoire
    for _ in range(3):
        fundraising(client, team)
    fourth = create(client, team.animator).json()
    assert (
        code(act(client, team.animator, f"/projects/{fourth['id']}/submit"))
        == "PROJECT_LIMIT_REACHED"
    )
    assert (
        code(act(client, team.animator, f"/projects/{big.json()['id']}/submit"))
        == "PROJECT_WRONG_STATE"
    )
    edit = client.patch(
        f"/api/v1/projects/{big.json()['id']}", {"title": "Trop tard"}, content_type=JSON,
        headers=bearer(team.animator),
    )  # fmt: skip
    assert code(edit) == "PROJECT_WRONG_STATE"
    assert act(client, team.member, f"/projects/{fourth['id']}/submit").status_code == 403
    assert act(client, None, f"/projects/{fourth['id']}/submit").status_code == 401
    closed = Team("Kirkissoye", Quartier.State.CONSTITUTION)
    waiting = create(client, closed.animator).json()
    assert (
        code(act(client, closed.animator, f"/projects/{waiting['id']}/submit"))
        == "QUARTIER_NOT_OPEN"
    )


def test_prj_02_start_requires_fundraising(client: Client) -> None:
    team = Team()
    project = fundraising(client, team)
    assert act(client, team.member, f"/projects/{project['id']}/start").status_code == 403
    started = act(client, team.animator, f"/projects/{project['id']}/start")
    assert (
        started.json()["status"] == "IN_PROGRESS" and started.json()["permissions"]["canComplete"]
    )
    assert (
        code(act(client, team.animator, f"/projects/{project['id']}/start"))
        == "PROJECT_WRONG_STATE"
    )


# Allocations (PRJ-04, RG-PRJ-04) --------------------------------------------------------------


def test_rg_prj_04_allocation_needs_a_second_treasurer_with_sms_code(client: Client) -> None:
    team = Team()
    team.fund(20_000)
    project = fundraising(client, team)
    path = f"/projects/{project['id']}/allocations"
    assert act(client, team.animator, path, {"amount": 5_000}).status_code == 403
    assert code(act(client, team.treasurer, path, {"amount": 50_000})) == "INSUFFICIENT_FUNDS"
    requested = act(client, team.treasurer, path, {"amount": 5_000})
    assert requested.status_code == 201
    allocation = requested.json()
    assert allocation["status"] == "PENDING" and allocation["requestedBy"] == "Fati Hamani"
    assert code(act(client, team.second, path, {"amount": 1_000})) == "ALLOCATION_PENDING"
    assert Notification.objects.filter(user=team.second, type="ALLOCATION_REQUESTED").exists()
    assert not allocation["canDecide"]  # le demandeur ne décide jamais
    seen = client.get(f"/api/v1/projects/{project['slug']}", headers=bearer(team.second)).json()
    assert seen["allocations"][0]["canDecide"]
    decision = f"/allocations/{allocation['id']}/decision"
    own = act(
        client, team.treasurer, decision, {"approve": True, "actionToken": "x" * 20}, str(uuid4())
    )
    assert code(own) == "SELF_APPROVAL_FORBIDDEN"  # jamais sa propre demande
    assert (
        act(
            client, team.member, decision, {"approve": True, "actionToken": "x" * 20}, str(uuid4())
        ).status_code
        == 403
    )
    no_code = act(
        client, team.second, decision, {"approve": True, "actionToken": "x" * 20}, str(uuid4())
    )
    assert code(no_code) == "ACTION_TOKEN_INVALID"
    assert (
        code(act(client, team.second, decision, {"approve": True, "actionToken": "x" * 20}))
        == "VALIDATION_ERROR"
    )
    key = str(uuid4())
    body = {"approve": True, "actionToken": action_token(team.second, allocation["id"])}
    approved = act(client, team.second, decision, body, key)
    assert approved.status_code == 200 and approved.json()["status"] == "APPROVED"
    assert approved.json()["decidedBy"] == "Moussa Ali"
    assert balance_of(team.coffre) == 15_000 and balance_of(project_account(project["id"])) == 5_000
    entry = LedgerTransaction.objects.get(type="PROJECT_ALLOCATION")
    assert entry.created_by_id == team.second.id
    # Même clé : même décision, aucune seconde écriture ; nouvelle clé : déjà décidée.
    assert act(client, team.second, decision, body, key).json()["status"] == "APPROVED"
    assert LedgerTransaction.objects.filter(type="PROJECT_ALLOCATION").count() == 1
    again = act(
        client,
        team.second,
        decision,
        {**body, "actionToken": action_token(team.second, allocation["id"])},
        str(uuid4()),
    )
    assert code(again) == "ALLOCATION_ALREADY_DECIDED"
    detail = client.get(f"/api/v1/projects/{project['slug']}").json()
    assert detail["collected"] == 5_000 and detail["balance"] == 5_000
    assert detail["allocations"][0]["status"] == "APPROVED"
    assert Notification.objects.filter(user=team.treasurer, type="ALLOCATION_APPROVED").exists()
    assert (
        act(
            client,
            team.treasurer,
            decision.replace(allocation["id"], str(uuid4())),
            body,
            str(uuid4()),
        ).status_code
        == 404
    )


def test_rg_prj_04_rejection_and_frozen_coffre(client: Client) -> None:
    team = Team()
    team.fund(10_000)
    project = fundraising(client, team)
    allocation = act(
        client, team.treasurer, f"/projects/{project['id']}/allocations", {"amount": 4_000}
    ).json()
    refusal = {"approve": False, "actionToken": action_token(team.second, allocation["id"])}
    refused = act(
        client, team.second, f"/allocations/{allocation['id']}/decision", refusal, str(uuid4())
    )
    assert refused.json()["status"] == "REJECTED"
    assert not LedgerTransaction.objects.filter(type="PROJECT_ALLOCATION").exists()
    Quartier.objects.filter(pk=team.quartier.pk).update(is_frozen=True)
    frozen = act(
        client, team.treasurer, f"/projects/{project['id']}/allocations", {"amount": 1_000}
    )
    assert code(frozen) == "QUARTIER_FROZEN"


def test_rg_prj_04_coffre_spent_before_the_decision(client: Client) -> None:
    team = Team()
    team.fund(6_000)
    project = fundraising(client, team)
    allocation = act(
        client, team.treasurer, f"/projects/{project['id']}/allocations", {"amount": 6_000}
    ).json()
    record_transaction(
        type="EXPENSE_PAYOUT", description="Achat",
        movements=[
            Movement(team.coffre, -2_000), Movement(system_account("EXTERNAL_PAYEES"), 2_000),
        ],
    )  # fmt: skip
    body = {"approve": True, "actionToken": action_token(team.second, allocation["id"])}
    late = act(client, team.second, f"/allocations/{allocation['id']}/decision", body, str(uuid4()))
    assert code(late) == "INSUFFICIENT_FUNDS"
    assert AllocationRequest.objects.get(pk=allocation["id"]).status == "PENDING"


# Clôture (PRJ-05, RG-PRJ-05, CA-PRJ-02) -------------------------------------------------------


def donate_to(project_id: str, amount: int, phone: str, donor: User | None = None) -> None:
    """Don confirmé au projet, inscrit au registre (le parcours complet est testé à l'étape 6)."""
    project = Project.objects.get(pk=project_id)
    Donation.objects.create(
        idempotency_key=uuid4(), donor=donor, donor_phone=phone, quartier=project.quartier,
        project=project, amount=amount, total_charged=amount, method="AIRTEL_MONEY",
        provider="mock", status=Donation.Status.SUCCEEDED,
    )  # fmt: skip
    record_transaction(
        type="DONATION", description="Don au projet",
        movements=[
            Movement(system_account("EXTERNAL_DONORS"), -amount),
            Movement(project_account(project_id), amount),
        ],
    )  # fmt: skip


def test_ca_prj_02_completion_returns_the_rest_to_the_coffre(
    client: Client, memory_media_storage: MemoryMediaStorage
) -> None:
    team = Team()
    project = fundraising(client, team)
    donor = User.objects.create_user("+22790000050", full_name="Donatrice")
    donate_to(project["id"], 30_000, "+22790000050", donor)
    donate_to(project["id"], 2_000, "+22790000051")
    record_transaction(
        type="EXPENSE_PAYOUT", description="Poubelles",
        movements=[
            Movement(project_account(project["id"]), -27_500),
            Movement(system_account("EXTERNAL_PAYEES"), 27_500),
        ],
    )  # fmt: skip
    act(client, team.animator, f"/projects/{project['id']}/start")
    complete = f"/projects/{project['id']}/complete"
    assert code(act(client, team.animator, complete, key=str(uuid4()))) == "PROJECT_PHOTOS_MISSING"
    project_row = Project.objects.get(pk=project["id"])
    for seed in (21, 22):
        assert send(client, memory_media_storage, team.animator, project_row, picture(seed=seed),
                    purpose="AFTER")["status"] == "READY"  # fmt: skip
    assert act(client, team.member, complete, key=str(uuid4())).status_code == 403
    assert code(act(client, team.animator, complete)) == "VALIDATION_ERROR"
    key = str(uuid4())
    done = act(client, team.animator, complete, key=key)
    assert done.status_code == 200
    body = done.json()
    assert body["status"] == "COMPLETED" and body["completedAt"] and len(body["afterPhotos"]) == 2
    # CA-PRJ-02 : solde du projet à zéro, reliquat inscrit au registre du coffre.
    assert body["balance"] == 0 and body["collected"] == 32_000
    assert balance_of(project_account(project["id"])) == 0 and balance_of(team.coffre) == 4_500
    release = LedgerTransaction.objects.get(type="PROJECT_RELEASE")
    coffre_page = client.get(f"/api/v1/quartiers/{team.quartier.id}/ledger").json()
    assert (
        coffre_page["items"][0]["type"] == "PROJECT_RELEASE"
        and coffre_page["items"][0]["amount"] == 4_500
    )
    assert release.created_by_id == team.animator.id
    # A9 : SMS à chaque donateur (une fois par numéro) et notification au donateur inscrit.
    sms = SmsMessage.objects.filter(template="project_closed")
    assert sms.count() == 2 and all("termine" in message.body for message in sms)
    assert Notification.objects.filter(user=donor, type="PROJECT_COMPLETED").exists()
    assert act(client, team.animator, complete, key=key).json()["status"] == "COMPLETED"
    assert LedgerTransaction.objects.filter(type="PROJECT_RELEASE").count() == 1
    assert code(act(client, team.animator, complete, key=str(uuid4()))) == "PROJECT_WRONG_STATE"


# Annulation (RG-PRJ-06) -----------------------------------------------------------------------


def test_rg_prj_06_cancellation_by_animator_then_treasurer(client: Client) -> None:
    team = Team()
    project = fundraising(client, team)
    donate_to(project["id"], 8_000, "+22790000052")
    cancel = f"/projects/{project['id']}/cancel"
    assert (
        code(act(client, team.animator, cancel, {"reason": ""}, str(uuid4()))) == "VALIDATION_ERROR"
    )
    assert code(act(client, team.treasurer, cancel, {}, str(uuid4()))) == "PROJECT_WRONG_STATE"
    requested = act(
        client, team.animator, cancel, {"reason": "Le terrain n’est plus disponible."}, str(uuid4())
    )
    assert requested.json()["status"] == "FUNDRAISING" and requested.json()["cancelRequested"]
    assert requested.json()["cancelledReason"] == "Le terrain n’est plus disponible."
    assert act(client, team.member, cancel, {}, str(uuid4())).status_code == 403
    viewer = client.get(f"/api/v1/projects/{project['slug']}", headers=bearer(team.second)).json()
    assert viewer["permissions"]["canConfirmCancel"]
    key = str(uuid4())
    confirmed = act(client, team.second, cancel, {}, key)
    assert confirmed.json()["status"] == "CANCELLED"
    assert balance_of(team.coffre) == 8_000 and balance_of(project_account(project["id"])) == 0
    assert (
        LedgerTransaction.objects.get(type="PROJECT_RELEASE").reason
        == "Le terrain n’est plus disponible."
    )
    sms = SmsMessage.objects.get(template="project_closed")
    assert "annule" in sms.body and len(sms.body) <= 160
    assert act(client, team.second, cancel, {}, key).json()["status"] == "CANCELLED"
    assert (
        code(act(client, team.animator, cancel, {"reason": "Encore"}, str(uuid4())))
        == "PROJECT_WRONG_STATE"
    )


def test_a9_donor_sms_keeps_the_link_even_with_a_long_title(client: Client, settings: Any) -> None:
    settings.APP_URL = "https://app.ecitoyen.test"
    team = Team()
    long_title = "Réhabilitation complète de la grande place du marché et de ses abords"
    project = create(client, team.animator, title=long_title).json()
    act(client, team.animator, f"/projects/{project['id']}/submit")
    open_account("PROJECT", "Projet", project_id=project["id"])
    donate_to(project["id"], 1_000, "+22790000054")
    cancel = f"/projects/{project['id']}/cancel"
    act(client, team.animator, cancel, {"reason": "Terrain indisponible"}, str(uuid4()))
    act(client, team.treasurer, cancel, {}, str(uuid4()))
    body = SmsMessage.objects.get(template="project_closed").body
    assert len(body) <= 160 and "annule" in body
    assert body.endswith("https://app.ecitoyen.test") or project["slug"] in body


def test_rg_prj_06_a_draft_is_dropped_directly(client: Client) -> None:
    team = Team()
    draft = create(client, team.animator).json()
    dropped = act(
        client,
        team.animator,
        f"/projects/{draft['id']}/cancel",
        {"reason": "Doublon du projet"},
        str(uuid4()),
    )
    assert dropped.json()["status"] == "CANCELLED"
    assert not LedgerTransaction.objects.filter(type="PROJECT_RELEASE").exists()


# Couverture et photos (PRJ-01, B16) -----------------------------------------------------------


def test_prj_01_cover_must_be_a_ready_photo_of_this_project(
    client: Client, memory_media_storage: MemoryMediaStorage
) -> None:
    team = Team()
    project = create(client, team.animator).json()
    row = Project.objects.get(pk=project["id"])
    cover = send(
        client, memory_media_storage, team.animator, row, picture(seed=31), purpose="COVER"
    )
    set_cover = client.patch(
        f"/api/v1/projects/{project['id']}", {"coverId": cover["id"]}, content_type=JSON,
        headers=bearer(team.animator),
    )  # fmt: skip
    assert set_cover.json()["cover"]["thumbUrl"].endswith("-thumb.webp")
    before = send(client, memory_media_storage, team.animator, row, picture(seed=32))
    wrong = client.patch(
        f"/api/v1/projects/{project['id']}", {"coverId": before["id"]}, content_type=JSON,
        headers=bearer(team.animator),
    )  # fmt: skip
    assert code(wrong) == "VALIDATION_ERROR"
    detail = client.get(f"/api/v1/projects/{project['slug']}", headers=bearer(team.animator)).json()
    assert [photo["id"] for photo in detail["beforePhotos"]] == [before["id"]]
    assert detail["permissions"]["canUploadPhotos"] and detail["minAfterPhotos"] == 2


def test_tra_01_project_ledger_and_donation_to_a_project(client: Client) -> None:
    team = Team()
    project = fundraising(client, team)
    donate_to(project["id"], 3_000, "+22790000053")
    page = client.get(f"/api/v1/projects/{project['id']}/ledger").json()
    assert page["balance"] == 3_000 and page["items"][0]["type"] == "DONATION"
    assert services.funds(Project.objects.get(pk=project["id"])) == services.Funds(3_000, 3_000)
    assert services.local_role(None, team.quartier.id) is None
