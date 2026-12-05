# Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Revisore di sicurezza, fine 0.5, punto 8: cosa vede un ospite dei dati di Atlante. Le righe che Atlante scrive
nello Storico (giri a pagamento, solleciti al cliente, revisori interni) e le note interne del cliente non
arrivano a un ospite, nemmeno in un progetto dove "gli ospiti vedono tutto". Da far crescere fino al portale
clienti (0.10), un controllo per ogni dato nuovo. Dati inventati."""

import pytest

from plane.atlante.models import Client
from plane.atlante.phases import record_by_person
from plane.atlante.tests.conftest import logged_in, make_issue
from plane.db.models import IssueActivity, Project


def history(user, video, issue):
    answer = logged_in(user).get(f"{video.base}/issues/{issue.id}/history/?activity_type=issue-property")
    assert answer.status_code == 200, answer.content
    return [row.get("comment") or "" for row in answer.data if str(row.get("field") or "").startswith("atlante")]


@pytest.mark.django_db
def test_a_guest_does_not_read_atlante_s_lines_of_the_history(team, video):
    Project.objects.filter(pk=video.project.pk).update(guest_view_all_features=True)
    issue = make_issue(video.project, video.states["montaggio"], name="Video inventato")
    IssueActivity.objects.create(
        issue=issue,
        project_id=issue.project_id,
        workspace_id=issue.workspace_id,
        actor=video.davide,
        verb="updated",
        field="atlante_phase",
        new_value="In montaggio",
        comment="Comincia il giro extra 1, a pagamento: il contratto comprende 2 giri.",
        epoch=1,
    )
    record_by_person(issue, video.davide, "ha scelto i revisori interni: Rick.")
    assert len(history(team.admin, video, issue)) == 2
    assert history(team.ospite, video, issue) == []


@pytest.mark.django_db
def test_a_guest_does_not_read_the_internal_notes_of_a_client(team):
    client = Client.objects.create(workspace=team.ws, name="Alfa Biscotti", code="ALF", internal_notes="Riservato")
    answer = logged_in(team.ospite).get(f"{team.base}/clients/{client.id}/")
    assert answer.status_code == 403
    listed = logged_in(team.ospite).get(f"{team.base}/clients/")
    assert listed.status_code == 403 or "Riservato" not in str(listed.content)


@pytest.mark.django_db
def test_a_guest_does_not_read_atlante_s_lines_from_the_profile_or_the_public_api(team, video):
    """Secondo revisore di sicurezza del giro, punto basso 3: le stesse righe arrivavano all'ospite dall'attività
    di una persona nel profilo e dall'API pubblica (con la sua chiave)."""
    from plane.atlante.tests.test_permessi_indirizzi import with_key

    Project.objects.filter(pk=video.project.pk).update(guest_view_all_features=True)
    issue = make_issue(video.project, video.states["montaggio"], name="Video inventato")
    record_by_person(issue, video.davide, "Il cliente ha chiesto modifiche: giro extra 1, a pagamento.")
    line = IssueActivity.objects.get(issue=issue, field="atlante_task")

    profile = f"/api/workspaces/spazio-prova/user-activity/{video.davide.id}/"
    seen_by_admin = logged_in(team.admin).get(profile)
    assert seen_by_admin.status_code == 200 and "giro extra" in str(seen_by_admin.content)
    seen_by_guest = logged_in(team.ospite).get(profile)
    assert seen_by_guest.status_code == 200 and "giro extra" not in str(seen_by_guest.content)

    api = with_key(team.ospite)
    listed = api.get(f"/api/v1/workspaces/spazio-prova/projects/{video.project.id}/work-items/{issue.id}/activities/")
    assert listed.status_code == 200 and "giro extra" not in str(listed.content)
    one = api.get(
        f"/api/v1/workspaces/spazio-prova/projects/{video.project.id}/work-items/{issue.id}/activities/{line.id}/"
    )
    assert one.status_code == 404
    assert "giro extra" in str(
        with_key(team.admin)
        .get(f"/api/v1/workspaces/spazio-prova/projects/{video.project.id}/work-items/{issue.id}/activities/")
        .content
    )


@pytest.mark.django_db
def test_the_csv_of_the_activity_of_a_person_has_no_atlante_line_for_a_guest(team, video):
    """Secondo revisore di sicurezza del giro: l'esportazione CSV dell'attività di una persona."""
    Project.objects.filter(pk=video.project.pk).update(guest_view_all_features=True)
    issue = make_issue(video.project, video.states["montaggio"], name="Video inventato")
    record_by_person(issue, video.davide, "Riga interna di prova.")
    day = IssueActivity.objects.get(issue=issue, field="atlante_task").created_at.date().isoformat()
    address = f"/api/workspaces/spazio-prova/user-activity/{video.davide.id}/export/"
    by_admin = logged_in(team.admin).post(address, {"date": day}, format="json")
    by_guest = logged_in(team.ospite).post(address, {"date": day}, format="json")
    assert by_admin.status_code == 200 and "atlante_task" in by_admin.content.decode()
    assert by_guest.status_code in (200, 403)
    if by_guest.status_code == 200:
        assert "atlante_task" not in by_guest.content.decode()
