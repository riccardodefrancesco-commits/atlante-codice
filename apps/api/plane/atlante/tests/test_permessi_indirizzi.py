# Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Revisore di sicurezza, fine 0.5, punto 12: un test "chi non può" per gli indirizzi che non lo avevano. Per ognuno
una persona di un altro spazio di lavoro, una persona tolta dallo spazio di lavoro e, dove l'indirizzo non è per gli
ospiti, un ospite; per l'API pubblica le stesse persone con una loro chiave. E i campi in più nelle richieste che
scrivono: si ignorano. Dati inventati."""

import secrets

import pytest
from rest_framework.test import APIClient

from plane.atlante.models import Client, ClientApproval, ClientMaterials, ProjectRole
from plane.atlante.tests.conftest import GUEST, MEMBER, logged_in, make_issue, make_user
from plane.db.models import APIToken, ProjectMember, WorkspaceMember

DENIED = (401, 403, 404)


def with_key(user):
    token = f"plane_api_{secrets.token_hex(16)}"
    APIToken.objects.create(user=user, label="Chiave di prova", token=token)
    client = APIClient()
    client.credentials(HTTP_X_API_KEY=token)
    return client


@pytest.fixture
def intruders(team, video):
    """Who must not get in: someone of another workspace, a person taken away from this one, a guest of the
    workspace who is not in the project."""
    gone = make_user("tolta")
    WorkspaceMember.objects.create(workspace=team.ws, member=gone, role=MEMBER, is_active=False)
    ProjectMember.objects.create(project=video.project, member=gone, role=MEMBER, workspace=team.ws, is_active=False)
    outside_guest = make_user("ospitefuori")
    WorkspaceMember.objects.create(workspace=team.ws, member=outside_guest, role=GUEST)
    return {"estraneo": team.estraneo, "tolta": gone, "ospite": outside_guest}


@pytest.mark.django_db
def test_the_workspace_addresses_refuse_who_is_not_of_the_workspace(team, video, intruders):
    issue = make_issue(video.project, video.states["montaggio"], name="Task inventata")
    base = "/api/atlante/workspaces/spazio-prova"
    client = Client.objects.create(workspace=team.ws, name="Alfa Biscotti", code="ALF")
    everybody = [
        f"{base}/notifiche/",
        f"{base}/notifiche/conto/",
        f"{base}/home/",
        f"{base}/il-tuo-lavoro/{video.davide.id}/",
        f"{base}/il-tuo-lavoro/{video.davide.id}/bacheca/",
        f"{base}/sfera/accesso/",
    ]
    team_only = [
        f"{base}/home/assegna/{issue.id}/",
        f"{base}/da-assegnare/",
        f"{base}/modelli/",
        f"{base}/clients/{client.id}/projects/",
    ]
    for who in ("estraneo", "tolta"):
        for address in everybody + team_only:
            answer = logged_in(intruders[who]).get(address)
            assert answer.status_code in DENIED, (who, address, answer.status_code)
    for address in team_only:
        answer = logged_in(intruders["ospite"]).get(address)
        assert answer.status_code in DENIED, ("ospite", address, answer.status_code)


@pytest.mark.django_db
def test_the_public_api_refuses_the_keys_of_who_is_not_in_the_project(team, video, intruders):
    issue = make_issue(video.project, video.states["montaggio"], name="Task inventata")
    base = "/api/v1/atlante/workspaces/spazio-prova"
    addresses = [
        f"{base}/da-assegnare/",
        f"{base}/projects/{video.project.id}/modello/",
        f"{base}/projects/{video.project.id}/ruoli/",
        f"{base}/projects/{video.project.id}/issues/{issue.id}/scelte/",
        f"{base}/projects/{video.project.id}/issues/{issue.id}/approvazione/",
        f"{base}/projects/{video.project.id}/issues/{issue.id}/materiali/",
        f"{base}/projects/{video.project.id}/issues/{issue.id}/revisioni/",
    ]
    for who, person in intruders.items():
        api = with_key(person)
        for address in addresses:
            answer = api.get(address)
            if answer.status_code == 405:  # only writes: PUT for the roles, POST for the others
                write = api.put if address.endswith("/ruoli/") else api.post
                answer = write(address, {"role": "editor", "member_ids": []}, format="json")
            if who == "ospite" and address.endswith("/da-assegnare/") and answer.status_code == 200:
                # The guest of the workspace is not in the project: nothing of it.
                assert str(issue.id) not in str(answer.content)
                continue
            assert answer.status_code in DENIED, (who, address, answer.status_code)


@pytest.mark.django_db
def test_a_client_ignores_the_fields_nobody_may_write(team):
    client = Client.objects.create(workspace=team.ws, name="Alfa Biscotti", code="ALF")
    answer = logged_in(team.admin).patch(
        f"{team.base}/clients/{client.id}/",
        {
            "name": "Alfa Biscotti srl",
            "workspace": "00000000-0000-4000-8000-000000000000",
            "archived_at": "2026-11-01T10:00:00Z",
            "created_by": str(team.estraneo.id),
        },
        format="json",
    )
    assert answer.status_code in (200, 400)
    client.refresh_from_db()
    assert client.workspace_id == team.ws.id and client.archived_at is None
    assert client.created_by_id != team.estraneo.id


@pytest.mark.django_db
def test_approval_materials_and_roles_ignore_the_fields_in_more(team, video):
    issue = make_issue(video.project, video.states["approvazione_cliente"], name="Video al cliente")
    admin = logged_in(team.admin)
    answer = admin.post(
        f"{video.atlante}/issues/{issue.id}/approvazione/",
        {"esito": "inviata", "round": 9, "status": "approvata", "decided_by": str(team.estraneo.id)},
        format="json",
    )
    assert answer.status_code in (200, 201, 400), answer.content
    for approval in ClientApproval.objects.filter(issue=issue):
        assert approval.round != 9 and approval.decided_by_id != team.estraneo.id
    admin.post(
        f"{video.atlante}/issues/{issue.id}/materiali/",
        {"azione": "mancano", "cosa": "Le foto del prodotto", "requested_by": str(team.estraneo.id), "issue": "x"},
        format="json",
    )
    asked = ClientMaterials.objects.filter(issue=issue)
    assert asked.exists() and all(row.requested_by_id == team.admin.id for row in asked)
    roles = admin.put(
        f"{video.atlante}/ruoli/",
        {"role": "editor", "member_ids": [str(video.virginia.id)], "project": "x", "created_by": str(team.estraneo.id)},
        format="json",
    )
    assert roles.status_code == 200
    assert not ProjectRole.objects.filter(created_by=team.estraneo).exists()
