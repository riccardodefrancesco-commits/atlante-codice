# Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""zeta3-progetti#59: Richieste in arrivo in the projects of the invented data. Every project with Richieste in
arrivo switched on needs its box (Plane's default Intake), which Plane creates only from the switch in the
project settings: the data commands create it with the project, migration 0011 gives it to the projects that
lack it."""

import importlib

import pytest
from django.apps import apps
from django.core.management import call_command
from rest_framework.test import APIClient

from plane.db.models import Intake, Project, User
from plane.atlante.tests.conftest import ADMIN, make_project


def ask(project, user):
    """A new request in Richieste in arrivo, from the interface, then the list."""
    client = APIClient()
    client.force_authenticate(user=user)
    base = f"/api/workspaces/{project.workspace.slug}/projects/{project.id}"
    created = client.post(f"{base}/intake-issues/", {"issue": {"name": "Richiesta inventata", "priority": "none"}}, format="json")
    listed = client.get(f"{base}/intake-issues/")
    return created.status_code, listed.status_code


@pytest.mark.contract
@pytest.mark.django_db
def test_the_prepared_projects_take_requests(instance, people_file):
    call_command("atlante_dati_collaudo", persone=people_file)
    alessandra = User.objects.get(first_name="Alessandra")
    projects = Project.objects.filter(workspace__slug="zeta3-collaudo", intake_view=True)
    assert projects.count() == 2
    for project in projects:
        assert Intake.objects.filter(project=project, is_default=True).count() == 1
        assert ask(project, alessandra) == (200, 200)


@pytest.mark.unit
@pytest.mark.django_db
def test_the_projects_without_their_box_get_it_once(team):
    lacking, _ = make_project(team.ws, "SENZA", [(team.admin, ADMIN)])
    switched_off, _ = make_project(team.ws, "SPENTO", [(team.admin, ADMIN)])
    Project.objects.filter(pk=lacking.pk).update(intake_view=True)
    Project.objects.filter(pk=switched_off.pk).update(intake_view=False)
    assert ask(Project.objects.get(pk=lacking.pk), team.admin)[1] == 404  # "Intake not found", as on the server

    migration = importlib.import_module("plane.atlante.migrations.0011_caselle_richieste_in_arrivo")
    migration.give_the_boxes(apps, None)
    migration.give_the_boxes(apps, None)  # once only

    assert Intake.objects.filter(project=lacking).count() == 1
    assert not Intake.objects.filter(project=switched_off).exists()
    assert ask(Project.objects.get(pk=lacking.pk), team.admin) == (200, 200)
