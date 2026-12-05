# Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Account obbligatorio nel Nuovo progetto (decision of 28 October, compito 03): the window sends the Account,
the person responsible for the tasks; without one, or with a guest, the project is not created."""

from unittest import mock

import pytest

from plane.atlante.models import ProjectRole
from plane.atlante.tests.conftest import MEMBER, logged_in
from plane.db.models import Project, ProjectMember


@pytest.fixture(autouse=True)
def _no_project_activity():
    with (
        mock.patch("plane.app.views.project.base.model_activity"),
        mock.patch("plane.app.views.project.base.base_host", return_value="http://testserver"),
    ):
        yield


def create(team, **more):
    data = {"name": "Progetto inventato", "identifier": "INV", "network": 2, **more}
    return logged_in(team.admin).post("/api/workspaces/spazio-prova/projects/", data, format="json")


def accounts(project):
    return list(ProjectRole.objects.filter(project=project, role="account").values_list("member_id", flat=True))


@pytest.mark.unit
@pytest.mark.django_db
def test_the_account_enters_the_project_in_its_role(team):
    response = create(team, atlante_account=str(team.membro.id))

    assert response.status_code == 201
    project = Project.objects.get(pk=response.data["id"])
    assert accounts(project) == [team.membro.id]
    assert ProjectMember.objects.get(project=project, member=team.membro).role == MEMBER


@pytest.mark.unit
@pytest.mark.django_db
def test_who_creates_the_project_can_be_its_account(team):
    response = create(team, atlante_account=str(team.admin.id))

    assert response.status_code == 201
    project = Project.objects.get(pk=response.data["id"])
    assert accounts(project) == [team.admin.id]
    assert ProjectMember.objects.filter(project=project, member=team.admin).count() == 1


@pytest.mark.unit
@pytest.mark.django_db
@pytest.mark.parametrize("who", [None, "", "ospite", "estraneo", "non-una-persona"])
def test_without_an_account_of_the_team_the_project_is_not_created(team, who):
    account = str(getattr(team, who).id) if who in ("ospite", "estraneo") else who

    response = create(team, atlante_account=account)

    assert response.status_code == 400
    assert response.data["atlante_account"]
    assert not Project.objects.filter(identifier="INV").exists()


@pytest.mark.unit
@pytest.mark.django_db
def test_plane_clients_without_the_field_keep_plane_behaviour(team):
    response = create(team)

    assert response.status_code == 201
    assert accounts(Project.objects.get(pk=response.data["id"])) == []
