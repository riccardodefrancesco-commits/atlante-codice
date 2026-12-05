# Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Release 0.5, the clean sheet of a task (screen 9, approved by Rick on 27 October; checks in
docs/specifica/13-design-system.md): "Passa a <fase dopo>" only for the executor and only when the round is
finished, the sections remembered for each person, the @ mention not read."""

import importlib

import pytest
from django.apps import apps

from plane.atlante.models import InternalReview, SectionState
from plane.atlante.tests.conftest import create, executors, logged_in, move
from plane.atlante.tests.test_revisioni import act, in_review
from plane.db.models import Issue, IssueActivity, IssueAssignee, IssueComment, Notification


def sheet_url(video, issue):
    return f"{video.atlante}/issues/{issue.id}/scheda/"


def sheet(client, video, issue):
    response = client.get(sheet_url(video, issue))
    assert response.status_code == 200, response.content
    return response.data


def post(client, video, issue, expected=200, **data):
    response = client.post(sheet_url(video, issue), data, format="json")
    assert response.status_code == expected, response.content
    return response.data


@pytest.mark.contract
@pytest.mark.django_db
def test_only_the_executor_passes_the_task_after_the_corrections(team, video):
    member = logged_in(team.membro)
    issue = in_review(member, video)
    virginia, giulia, rick = logged_in(video.virginia), logged_in(video.giulia), logged_in(video.rick)
    act(giulia, video, issue, azione="correzione", testo="Il titolo entra troppo presto.", riferimento="0:12")

    # Rick has not looked and a correction has no tick: off, with the sentence of the design.
    button = sheet(virginia, video, issue)["pass"]
    assert (button["name"], button["enabled"], button["reason"]) == (
        "Approvazione cliente",
        False,
        "Si accende dopo le correzioni",
    )
    assert "Si accende dopo le correzioni" in post(virginia, video, issue, 400, azione="passa")["error"]
    # Only the executor sees it.
    assert sheet(giulia, video, issue)["pass"] is None
    assert sheet(member, video, issue)["pass"] is None
    assert "solo l'esecutore" in post(giulia, video, issue, 400, azione="passa")["error"]

    act(giulia, video, issue, azione="visto")
    correction = act(rick, video, issue, azione="visto")["blocks"][0]["corrections"][0]
    assert sheet(virginia, video, issue)["pass"]["enabled"] is False  # the tick is still missing
    act(virginia, video, issue, azione="fatta", correzione=correction["id"], fatta=True)
    assert sheet(virginia, video, issue)["pass"] == {
        "state_id": str(video.states["approvazione_cliente"].id),
        "name": "Approvazione cliente",
        "enabled": True,
        "reason": None,
        "closes": False,  # only into Fatto (pezzo 7)
    }

    data = post(virginia, video, issue, azione="passa")
    issue.refresh_from_db()
    assert issue.state_id == video.states["approvazione_cliente"].id
    assert data["state_name"] == "Approvazione cliente"
    assert IssueActivity.objects.filter(
        issue=issue, actor=video.virginia, comment="ha passato la task alla fase Approvazione cliente."
    ).exists()
    # In a client's phase there is no button for anyone: the approval box has its own.
    assert executors(issue) == {video.davide.id}
    assert sheet(logged_in(video.davide), video, issue)["pass"] is None
    assert InternalReview.objects.get(issue=issue).closed_at is not None


@pytest.mark.contract
@pytest.mark.django_db
def test_without_corrections_the_button_waits_for_every_look(team, video):
    issue = in_review(logged_in(team.membro), video)
    virginia = logged_in(video.virginia)
    act(logged_in(video.giulia), video, issue, azione="visto")
    assert sheet(virginia, video, issue)["pass"]["reason"] == "Si accende quando hanno guardato tutti"
    act(logged_in(video.rick), video, issue, azione="visto")
    assert sheet(virginia, video, issue)["pass"]["enabled"] is True


@pytest.mark.contract
@pytest.mark.django_db
def test_a_working_phase_passes_to_the_next_one(team, video):
    member = logged_in(team.membro)
    issue, _ = create(member, video)
    issue = move(member, video, issue, "montaggio")
    virginia = logged_in(video.virginia)
    assert sheet(virginia, video, issue)["pass"] == {
        "state_id": str(video.states["revisione_interna"].id),
        "name": "Revisione interna",
        "enabled": True,
        "reason": None,
        "closes": False,  # only into Fatto (pezzo 7)
    }
    post(virginia, video, issue, azione="passa")
    issue.refresh_from_db()
    assert issue.state_id == video.states["revisione_interna"].id  # the phase of the cover is skipped
    assert executors(issue) == {video.virginia.id}  # she corrects what she edited


@pytest.mark.contract
@pytest.mark.django_db
def test_the_cover_passes_from_its_graphics_to_the_review(team, video):
    member = logged_in(team.membro)
    issue, _ = create(member, video)
    cover = Issue.objects.get(parent=issue)
    assert sheet(logged_in(video.edoardo), video, cover)["pass"]["name"] == "Revisione interna"


@pytest.mark.contract
@pytest.mark.django_db
def test_the_sections_are_remembered_for_each_person(team, video):
    issue = in_review(logged_in(team.membro), video)
    giulia, rick = logged_in(video.giulia), logged_in(video.rick)
    data = post(giulia, video, issue, azione="sezione", sezione="descrizione", modo="chiusa")
    assert data["sections"]["descrizione"]["mode"] == "chiusa"
    post(giulia, video, issue, azione="sezione", sezione="descrizione", modo="aperta")
    assert sheet(giulia, video, issue)["sections"]["descrizione"]["mode"] == "aperta"
    assert SectionState.objects.filter(issue=issue, member=video.giulia).count() == 1
    assert sheet(rick, video, issue)["sections"] == {}  # another person still sees what opens by itself
    assert "Sezione sconosciuta" in post(giulia, video, issue, 400, azione="sezione", sezione="x", modo="chiusa")["error"]
    assert "chiusa oppure aperta" in post(giulia, video, issue, 400, azione="sezione", sezione="storico", modo="x")["error"]
    assert "Indica l'azione" in post(giulia, video, issue, 400, azione="cancella")["error"]


@pytest.mark.contract
@pytest.mark.django_db
def test_an_unread_mention_opens_the_comments_until_it_is_read(team, video):
    issue = in_review(logged_in(team.membro), video)
    comment = IssueComment.objects.create(
        issue=issue, project=video.project, workspace=team.ws, comment_html="<p>@Virginia la musica nuova</p>"
    )
    activity = IssueActivity.objects.create(
        issue=issue,
        project=video.project,
        workspace=team.ws,
        verb="created",
        field="comment",
        issue_comment=comment,
        actor=video.giulia,
    )
    Notification.objects.create(
        workspace=team.ws,
        project=video.project,
        receiver=video.virginia,
        triggered_by=video.giulia,
        sender="in_app:issue_activities:mentioned",
        entity_identifier=issue.id,
        entity_name="issue",
        title="ti ha chiamato",
        data={"issue": {"id": str(issue.id)}, "issue_activity": {"id": str(activity.id)}},
    )
    virginia = logged_in(video.virginia)
    assert sheet(virginia, video, issue)["mention"]["comment_id"] == str(comment.id)
    assert sheet(logged_in(video.rick), video, issue)["mention"] is None
    assert post(virginia, video, issue, azione="letto")["mention"] is None
    mention = Notification.objects.get(receiver=video.virginia, sender="in_app:issue_activities:mentioned")
    assert mention.read_at is not None


@pytest.mark.contract
@pytest.mark.django_db
def test_guests_and_strangers_never_see_the_sheet(team, video):
    issue, _ = create(logged_in(team.membro), video)
    for person in (team.ospite, team.estraneo):
        client = logged_in(person)
        assert client.get(sheet_url(video, issue)).status_code == 403
        assert client.post(sheet_url(video, issue), {"azione": "letto"}, format="json").status_code == 403


@pytest.mark.contract
@pytest.mark.django_db
def test_the_tasks_already_in_review_go_to_who_corrects(team, video):
    """Migration 0010: before release 0.5 the reviewers were the executors of "Revisione interna"."""
    issue = in_review(logged_in(team.membro), video)
    IssueAssignee.objects.filter(issue=issue).delete()
    for person in (video.giulia, video.rick):
        IssueAssignee.objects.create(issue=issue, assignee=person, project=video.project, workspace=team.ws)
    migration = importlib.import_module("plane.atlante.migrations.0010_scheda_della_task")
    migration.fixers_execute_reviews(apps, None)
    assert executors(issue) == {video.virginia.id}
