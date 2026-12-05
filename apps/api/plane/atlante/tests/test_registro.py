# Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Revisore di sicurezza, fine 0.5, punto 7: ogni azione importante lascia una riga con chi l'ha fatta. Clienti,
cliente di un progetto, ruoli e modello, viste della Sfera eliminate e "Annulla la copia" nel registro dello spazio
di lavoro (atlante_workspace_log); invio al cliente e risposta registrata nello Storico con la persona come autore.
Dati inventati."""

import pytest

from plane.atlante.models import Client, SferaView, WorkspaceLog
from plane.atlante.tests.conftest import logged_in
from plane.atlante.tests.test_duplicare_05 import copy_of, duplicate_url, reel, undo_url  # noqa: F401
from plane.db.models import IssueActivity, IssueView


def actions(team):
    return [(row.action, row.actor_id) for row in WorkspaceLog.objects.filter(workspace=team.ws).order_by("created_at")]


@pytest.mark.django_db
def test_the_changes_of_a_client_are_in_the_register(team):
    admin = logged_in(team.admin)
    created = admin.post(f"{team.base}/clients/", {"name": "Alfa Biscotti", "code": "ALF"}, format="json")
    assert created.status_code == 201
    client = Client.objects.get(code="ALF")
    admin.patch(f"{team.base}/clients/{client.id}/", {"included_revisions": 4, "internal_notes": "Riservato"}, format="json")
    admin.post(f"{team.base}/clients/{client.id}/archive/")
    admin.post(f"{team.base}/clients/{client.id}/restore/")
    assert [action for action, _ in actions(team)] == [
        "cliente_creato",
        "cliente_modificato",
        "cliente_archiviato",
        "cliente_ripristinato",
    ]
    assert {actor for _, actor in actions(team)} == {team.admin.id}
    changed = WorkspaceLog.objects.get(action="cliente_modificato").detail
    # Who changes the included rounds, which decide what is paid: from 2 to 4. The notes only as "cambiate".
    assert "included_revisions: 2 -> 4" in changed and "note interne cambiate" in changed
    assert "Riservato" not in changed


@pytest.mark.django_db
def test_client_roles_and_template_of_a_project_are_in_the_register(team, video):
    admin = logged_in(team.admin)
    client = Client.objects.create(workspace=team.ws, name="Delta Vini", code="DLT")
    assert admin.put(f"{video.atlante}/client/", {"client_id": str(client.id)}, format="json").status_code == 200
    assert admin.put(f"{video.atlante}/client/", {"client_id": None}, format="json").status_code == 200
    roles = admin.put(
        f"{video.atlante}/ruoli/", {"role": "editor", "member_ids": [str(video.virginia.id)]}, format="json"
    )
    assert roles.status_code == 200
    rows = WorkspaceLog.objects.filter(project=video.project).order_by("created_at")
    assert [row.action for row in rows] == ["cliente_collegato", "cliente_scollegato", "ruolo_cambiato"]
    assert all(row.actor_id == team.admin.id for row in rows)
    assert "Virginia" in rows.last().detail


@pytest.mark.django_db
def test_undoing_a_copy_is_in_the_register_and_in_the_history_of_the_task(team, video, reel):  # noqa: F811
    member = logged_in(team.membro)
    copy = copy_of(member.post(duplicate_url(video, reel), {}, format="json"))
    assert member.post(undo_url(video.project.id, copy.id), {}, format="json").status_code == 200
    row = WorkspaceLog.objects.get(action="copia_annullata")
    assert row.actor_id == team.membro.id and row.project_id == video.project.id
    line = IssueActivity.objects.filter(issue=reel, field="atlante_task").order_by("-created_at").first()
    assert line.actor_id == team.membro.id and "ha annullato la copia" in line.comment


@pytest.mark.django_db
def test_a_view_of_the_sfera_taken_away_is_in_the_register(team):
    admin = logged_in(team.admin)
    made = admin.post(
        "/api/atlante/workspaces/spazio-prova/sfera/viste/", {"name": "Vista da togliere"}, format="json"
    )
    assert made.status_code == 201, made.content
    view_id = made.json()["id"]
    assert admin.delete(f"/api/atlante/workspaces/spazio-prova/sfera/viste/{view_id}/").status_code == 204
    row = WorkspaceLog.objects.get(action="vista_eliminata")
    assert row.actor_id == team.admin.id and row.detail == "Vista da togliere"
    assert IssueView.all_objects.filter(pk=view_id).exists() and SferaView.objects.exists()
