# Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""The invented test data: created only in the test environment, never twice."""

import secrets
from datetime import timedelta

import pytest
from django.core.management import call_command
from django.utils import timezone
from django.core.management.base import CommandError

from plane.atlante.models import Client, IssueClient, PhaseEntry, ProjectClient, ProjectRole, ProjectTemplate
from plane.db.models import (
    Issue,
    IssueAssignee,
    Notification,
    Project,
    ProjectMember,
    User,
    Workspace,
    WorkspaceMember,
)
from plane.license.models import Instance, InstanceAdmin, InstanceConfiguration

PASSWORD = "password-di-prova-per-i-test"


@pytest.fixture
def instance(db):
    return Instance.objects.create(
        instance_name="Atlante prova",
        instance_id=secrets.token_hex(12),
        current_version="1.0.0",
        latest_version="1.0.0",
        last_checked_at=timezone.now(),
    )


@pytest.fixture
def test_environment(monkeypatch):
    monkeypatch.setenv("ATLANTE_AMBIENTE", "prova")
    monkeypatch.setenv("ATLANTE_PASSWORD_PROVA", PASSWORD)


@pytest.mark.unit
@pytest.mark.django_db
def test_refuses_outside_test_environment(instance, monkeypatch):
    monkeypatch.delenv("ATLANTE_AMBIENTE", raising=False)
    monkeypatch.setenv("ATLANTE_PASSWORD_PROVA", PASSWORD)
    with pytest.raises(CommandError):
        call_command("atlante_dati_prova")
    assert not Workspace.objects.exists()


@pytest.mark.unit
@pytest.mark.django_db
def test_creates_invented_workspace(instance, test_environment):
    call_command("atlante_dati_prova")

    workspace = Workspace.objects.get(slug="zeta3-prova")
    assert WorkspaceMember.objects.filter(workspace=workspace).count() == 7
    # Only invented people; the other user is the "Atlante" automation, which cannot sign in.
    assert all(u.email.endswith("@esempio.it") for u in User.objects.filter(is_bot=False))
    assert list(User.objects.filter(is_bot=True).values_list("is_active", flat=True)) == [False]
    assert User.objects.get(email="admin@esempio.it").check_password(PASSWORD)
    assert User.objects.get(email="anna@esempio.it").user_timezone == "Europe/Rome"
    assert InstanceAdmin.objects.filter(user__email="admin@esempio.it").exists()
    instance.refresh_from_db()
    assert instance.is_setup_done is True
    assert InstanceConfiguration.objects.get(key="ENABLE_SIGNUP").value == "0"

    projects = Project.objects.filter(workspace=workspace)
    assert projects.count() == 7
    assert not projects.filter(cycle_view=True).exists()  # cycles hidden
    assert Issue.issue_objects.filter(workspace=workspace).count() == 6 * 33 + 12  # 6 videos with their covers

    # The Video project (assaggio B): template, roles, and tasks already moved by the phase rules.
    assert ProjectTemplate.objects.get(project__identifier="ALFV").template == "video"
    reel = Issue.issue_objects.get(project__identifier="ALFV", name="Reel evento di novembre")
    assert reel.state.name == "Revisione interna"
    executors = IssueAssignee.objects.filter(issue=reel).values_list("assignee__email", flat=True)
    assert set(executors) == {"elena@esempio.it"}  # release 0.5: who corrects, the editor
    assert PhaseEntry.objects.filter(issue=reel).count() == 6

    guest_projects = ProjectMember.objects.filter(member__email="fabio@esempio.it").values_list(
        "project__identifier", flat=True
    )
    assert sorted(guest_projects) == ["ALFA", "ALFV"]

    # Invented clients: one per client project, none on VIDEO and INT, own clients on VIDEO items.
    assert Client.objects.filter(workspace=workspace).count() == 4
    assert ProjectClient.objects.get(project__identifier="ALFA").client.code == "ALFB"
    assert not ProjectClient.objects.filter(project__identifier__in=["VIDEO", "INT"]).exists()
    video_items = Issue.issue_objects.filter(project__identifier="VIDEO").count()
    assert IssueClient.objects.filter(project__identifier="VIDEO").count() == video_items

    # Every work item has a readable creator, not an empty one.
    assert not Issue.issue_objects.filter(workspace=workspace, created_by__isnull=True).exists()

    # Rick, 10 November: every project has an Account (Anna), so that "Progetti senza Account" in the Home shows
    # only real cases; one is left without, to try the box. Asked again, nothing changes.
    with_account = ProjectRole.objects.filter(project__workspace=workspace, role="account")
    assert sorted(with_account.values_list("project__identifier", flat=True)) == [
        "ALFA",
        "ALFV",
        "BETA",
        "DELTA",
        "INT",
        "VIDEO",
    ]
    assert set(with_account.values_list("member__email", flat=True)) == {"anna@esempio.it"}
    call_command("atlante_dati_prova", account_vecchi_progetti=True)
    assert with_account.count() == 6
    ProjectRole.objects.filter(project__identifier="BETA", role="account").delete()
    call_command("atlante_dati_prova", account_vecchi_progetti=True)
    assert with_account.count() == 6 and not with_account.filter(project__identifier="GAMMA").exists()


@pytest.mark.unit
@pytest.mark.django_db
def test_adds_clients_to_data_created_before_clients(instance, test_environment):
    call_command("atlante_dati_prova")
    Client.all_objects.all().delete()  # as if the data came from piece 1
    IssueClient.objects.all().delete()
    ProjectClient.objects.all().delete()
    call_command("atlante_dati_prova")
    assert Client.objects.count() == 4


@pytest.mark.unit
@pytest.mark.django_db
def test_does_not_run_twice(instance, test_environment):
    call_command("atlante_dati_prova")
    with pytest.raises(CommandError):
        call_command("atlante_dati_prova")


@pytest.mark.unit
@pytest.mark.django_db
def test_extra_items_for_speed_test(instance, test_environment):
    call_command("atlante_dati_prova")
    call_command("atlante_dati_prova", lavori_extra=60)
    assert Issue.issue_objects.filter(workspace__slug="zeta3-prova").count() == 6 * 33 + 12 + 60


@pytest.mark.unit
@pytest.mark.django_db
def test_client_codes_get_four_letters_only_in_zeta3_prova(instance, test_environment):
    call_command("atlante_dati_prova")
    workspace = Workspace.objects.get(slug="zeta3-prova")
    Client.objects.filter(workspace=workspace, name="Alfa Biscotti").update(code="ALF")
    Client.objects.filter(workspace=workspace, name="Beta Moda").update(code="BET")
    other = Workspace.objects.create(name="Zeta3 Collaudo", slug="zeta3-collaudo", owner=workspace.owner)
    untouched = Client.objects.create(workspace=other, name="Alfa Biscotti", code="ALF")

    call_command("atlante_dati_prova", codici_clienti=True)

    codes = dict(Client.objects.filter(workspace=workspace).values_list("name", "code"))
    assert codes["Alfa Biscotti"] == "ALFB" and codes["Beta Moda"] == "BTMD"
    assert all(len(code) == 4 for code in codes.values())
    untouched.refresh_from_db()
    assert untouched.code == "ALF"


@pytest.mark.unit
@pytest.mark.django_db
def test_the_notices_put_off_come_back_now_only_in_zeta3_prova(instance, test_environment):
    """For the test of the notice that comes back (riprova del pezzo 6), without waiting a day."""
    call_command("atlante_dati_prova")
    workspace = Workspace.objects.get(slug="zeta3-prova")
    anna = User.objects.get(email="anna@esempio.it")
    other = Workspace.objects.create(name="Altro spazio", slug="altro-spazio", owner=workspace.owner)
    later = timezone.now() + timedelta(days=3)
    here = Notification.objects.create(
        workspace=workspace, receiver=anna, entity_name="issue", sender="in_app", snoozed_till=later
    )
    elsewhere = Notification.objects.create(
        workspace=other, receiver=anna, entity_name="issue", sender="in_app", snoozed_till=later
    )
    call_command("atlante_dati_prova", torna_rimandate=True)
    here.refresh_from_db()
    elsewhere.refresh_from_db()
    assert here.snoozed_till <= timezone.now()
    assert elsewhere.snoozed_till == later
