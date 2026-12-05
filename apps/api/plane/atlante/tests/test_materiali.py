# Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Release 0.4: the delivery times start when the client has sent all the materials (Condizioni Generali
3.0, article 5.4; design system, table 15). While they are missing the task waits and the days do not run."""

from datetime import timedelta

import pytest

from plane.atlante.models import ClientMaterials, ProjectRole, TaskAssignment, TaskDate
from plane.atlante.phases import as_on, today
from plane.atlante.tests.conftest import create, executors, logged_in, move
from plane.atlante.working_days import add_working_days
from plane.db.models import Issue, IssueActivity


def materials_url(video, issue):
    return f"{video.atlante}/issues/{issue.id}/materiali/"


def ask(client, video, issue, cosa="i testi e le foto del prodotto", **extra):
    response = client.post(materials_url(video, issue), {"azione": "mancano", "cosa": cosa, **extra}, format="json")
    assert response.status_code == 200, response.content
    return Issue.objects.get(pk=issue.pk), response.data["materials"]


def arrived(client, video, issue):
    response = client.post(materials_url(video, issue), {"azione": "arrivati"}, format="json")
    assert response.status_code == 200, response.content
    return Issue.objects.get(pk=issue.pk)


def history(issue):
    return list(
        IssueActivity.objects.filter(issue=issue, field="atlante_phase")
        .order_by("created_at")
        .values_list("comment", flat=True)
    )


@pytest.mark.contract
@pytest.mark.django_db
def test_the_days_wait_for_the_materials_and_start_when_they_arrive(team, video):
    member = logged_in(team.membro)
    started = today() - timedelta(days=10)
    # In montaggio ten days ago, Standard: the editor had 7 working days from then.
    with as_on(started):
        issue, _ = create(member, video, priority="medium")
        issue = move(member, video, issue, "montaggio")
    assert issue.target_date == add_working_days(started, 7)

    issue, box = ask(member, video, issue)
    assert issue.target_date is None
    assert executors(issue) == {video.virginia.id}  # the editor keeps the task
    assert box == {
        "missing": "i testi e le foto del prodotto",
        "requested_on": today().isoformat(),
        "requested_by": "Membro",
        "stops_deadline": True,
    }
    assert any(
        line.startswith("In attesa dei materiali del cliente: mancano i testi e le foto") for line in history(issue)
    )

    issue = arrived(member, video, issue)
    # The 7 working days start again from the arrival, not from the assignment.
    assert issue.target_date == add_working_days(today(), 7)
    assert TaskAssignment.objects.get(issue=issue).assigned_on == today()
    assert history(issue)[-1].endswith("(Standard: 7 giorni lavorativi dall'arrivo dei materiali).")
    assert member.get(materials_url(video, issue)).data == {"materials": None}


@pytest.mark.contract
@pytest.mark.django_db
def test_while_waiting_nothing_counts_the_days(team, video):
    member = logged_in(team.membro)
    issue, _ = create(member, video, priority="medium")
    issue = move(member, video, issue, "girato")
    issue, _ = ask(member, video, issue)

    # A new phase gives the work to its people, but the delivery date waits.
    issue = move(member, video, issue, "montaggio")
    assert executors(issue) == {video.virginia.id}
    assert issue.target_date is None
    assert "La consegna si calcola quando arrivano i materiali del cliente (articolo 5.4)." in history(issue)[-1]
    # A new urgency does not count either.
    response = member.patch(f"{video.base}/issues/{issue.id}/", {"priority": "urgent"}, format="json")
    assert response.status_code == 204
    assert Issue.objects.get(pk=issue.pk).target_date is None

    issue = arrived(member, video, issue)
    assert issue.target_date == add_working_days(today(), 1)  # Urgente, from the arrival


@pytest.mark.contract
@pytest.mark.django_db
def test_a_date_of_the_task_does_not_wait(team, video):
    """The shooting day is fixed with the client: the materials do not move it."""
    member = logged_in(team.membro)
    issue, _ = create(member, video)
    shooting = today() + timedelta(days=9)
    TaskDate.objects.create(issue=issue, kind="riprese", day=shooting)
    issue, box = ask(member, video, issue)
    assert box["stops_deadline"] is False
    issue = move(member, video, issue, "da_girare")
    assert issue.target_date == shooting


@pytest.mark.contract
@pytest.mark.django_db
def test_to_assign_while_waiting(team, video):
    """Nobody in the role: assigned by hand while the materials are missing, the days still wait."""
    member = logged_in(team.membro)
    ProjectRole.objects.filter(project=video.project, role="editor").delete()
    issue, _ = create(member, video, priority="medium")
    issue, _ = ask(member, video, issue)
    issue = move(member, video, issue, "montaggio")
    assert executors(issue) == set()
    response = member.patch(
        f"{video.base}/issues/{issue.id}/", {"assignee_ids": [str(video.daniele.id)]}, format="json"
    )
    assert response.status_code == 204
    assert Issue.objects.get(pk=issue.pk).target_date is None
    issue = arrived(member, video, issue)
    assert issue.target_date == add_working_days(today(), 7)


@pytest.mark.contract
@pytest.mark.django_db
def test_arrived_with_nobody_assigned(team, video):
    member = logged_in(team.membro)
    ProjectRole.objects.filter(project=video.project, role="editor").delete()
    issue, _ = create(member, video, priority="medium")
    issue = move(member, video, issue, "montaggio")
    issue, _ = ask(member, video, issue)
    issue = arrived(member, video, issue)
    assert issue.target_date is None
    assert history(issue)[-1].endswith("La consegna si calcola quando qualcuno viene assegnato.")


@pytest.mark.contract
@pytest.mark.django_db
def test_the_requests_that_make_no_sense_are_refused(team, video):
    member = logged_in(team.membro)
    issue, _ = create(member, video)
    url = materials_url(video, issue)
    assert member.post(url, {"azione": "arrivati"}, format="json").status_code == 400  # nothing to wait for
    assert member.post(url, {"azione": "mancano", "cosa": "  "}, format="json").status_code == 400
    future = (today() + timedelta(days=1)).isoformat()
    assert (
        member.post(url, {"azione": "mancano", "cosa": "foto", "richiesti_il": future}, format="json").status_code
        == 400
    )
    earlier = (today() - timedelta(days=8)).isoformat()
    _, box = ask(member, video, issue, cosa="gli accessi al sito", richiesti_il=earlier)
    assert box["requested_on"] == earlier
    assert member.post(url, {"azione": "mancano", "cosa": "altro"}, format="json").status_code == 400  # one at a time
    assert ClientMaterials.objects.filter(issue=issue).count() == 1


@pytest.mark.contract
@pytest.mark.django_db
def test_guests_and_strangers_cannot(team, video):
    member = logged_in(team.membro)
    issue, _ = create(member, video)
    url = materials_url(video, issue)
    for person in (team.ospite, team.estraneo):
        client = logged_in(person)
        assert client.get(url).status_code in (403, 404)
        assert client.post(url, {"azione": "mancano", "cosa": "foto"}, format="json").status_code in (403, 404)
    assert not ClientMaterials.objects.exists()


@pytest.mark.contract
@pytest.mark.django_db
def test_the_cover_follows_the_video_when_the_materials_arrive(team, video):
    member = logged_in(team.membro)
    issue, _ = create(member, video, priority="high")
    cover = Issue.issue_objects.get(parent=issue)
    issue, _ = ask(member, video, issue)
    issue = move(member, video, issue, "montaggio")
    issue = arrived(member, video, issue)
    assert issue.target_date == add_working_days(today(), 3)
    assert Issue.objects.get(pk=cover.pk).target_date == issue.target_date
