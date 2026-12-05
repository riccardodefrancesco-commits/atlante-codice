# Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""The admins of the workspace are members of every project (Rick, 1 November 2026; workspace_admins.py): the work
of a project they did not create or join does not disappear from their Sfera di cristallo."""

from unittest import mock

import pytest

from plane.atlante.tests.conftest import ADMIN, MEMBER, logged_in, make_issue, make_project
from plane.atlante.workspace_admins import admins_in_every_project
from plane.db.models import Project, ProjectMember, ProjectUserProperty, WorkspaceMember

BASE = "/api/atlante/workspaces/spazio-prova"


def member_of(project, user):
    return ProjectMember.objects.filter(project=project, member=user, is_active=True).exists()


@pytest.fixture(autouse=True)
def _no_project_activity():
    with (
        mock.patch("plane.app.views.project.base.model_activity"),
        mock.patch("plane.app.views.project.base.base_host", return_value="http://testserver"),
    ):
        yield


@pytest.mark.unit
@pytest.mark.django_db
def test_a_project_made_by_someone_else_has_the_admin_in_it(team):
    data = {"name": "Epsilon Viaggi sito", "identifier": "EPS", "network": 2, "atlante_account": str(team.membro.id)}
    response = logged_in(team.membro).post("/api/workspaces/spazio-prova/projects/", data, format="json")

    assert response.status_code == 201
    project = Project.objects.get(pk=response.data["id"])
    # At the next visit of the admin, before the Sfera asks for its data.
    logged_in(team.admin).get(f"{BASE}/sfera/accesso/")
    assert ProjectMember.objects.get(project=project, member=team.admin).role == ADMIN
    assert ProjectUserProperty.objects.filter(project=project, user=team.admin).exists()
    # Who is not admin is not added.
    assert not member_of(project, team.ospite)


@pytest.mark.unit
@pytest.mark.django_db
def test_who_becomes_admin_enters_every_project(team):
    one, _ = make_project(team.ws, "UNO", [(team.admin, ADMIN)])
    two, _ = make_project(team.ws, "DUE", [(team.membro, MEMBER)])
    assert not member_of(one, team.membro) and member_of(two, team.membro)

    WorkspaceMember.objects.filter(workspace=team.ws, member=team.membro).update(role=ADMIN)
    logged_in(team.membro).get(f"{BASE}/sfera/")

    assert member_of(one, team.membro)
    # Already a member: keeps their role in the project.
    assert ProjectMember.objects.get(project=two, member=team.membro).role == MEMBER


@pytest.mark.unit
@pytest.mark.django_db
def test_the_sfera_of_the_admin_has_every_project(team):
    project, states = make_project(team.ws, "EPS", [(team.membro, MEMBER)])
    make_issue(project, states["started"], name="Pagina offerte autunno")
    admin = logged_in(team.admin)

    # The visit (the entry of the menu) makes the admin a member, as for the ways without signals.
    assert admin.get(f"{BASE}/sfera/accesso/").json() == {"vede": True}
    assert member_of(project, team.admin)
    names = {issue["name"] for issue in admin.get(f"{BASE}/sfera/").json()["issues"]}
    assert "Pagina offerte autunno" in names


@pytest.mark.unit
@pytest.mark.django_db
def test_nothing_twice_and_back_in_if_they_had_left(team):
    project, _ = make_project(team.ws, "INT", [(team.membro, MEMBER)])
    assert admins_in_every_project(team.ws.id) == 1
    assert admins_in_every_project(team.ws.id) == 0
    ProjectMember.objects.filter(project=project, member=team.admin).update(is_active=False)

    admins_in_every_project(team.ws.id)

    assert member_of(project, team.admin)
    assert ProjectMember.objects.filter(project=project, member=team.admin).count() == 1
    # Another workspace is not touched.
    assert not ProjectMember.objects.filter(project=project, member=team.estraneo).exists()
