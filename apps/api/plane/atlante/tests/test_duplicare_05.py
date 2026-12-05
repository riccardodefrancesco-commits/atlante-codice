# Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Duplicare task e progetti (compito 03, pezzo 8; zeta3-progetti, docs/proposta-chiudere-e-duplicare.md): what the
copy takes and what it leaves, "Annulla", who can and who cannot, the project with its window.

No fixed date meets the real clock here: the days are counted from the day the test runs."""

from datetime import timedelta

import pytest
from django.utils import timezone

from plane.atlante import duplicate
from plane.atlante.models import (
    Client,
    ClientApproval,
    InternalReview,
    PhaseBinding,
    ProjectClient,
    ProjectRole,
    ProjectTemplate,
    TaskCopy,
    TaskDate,
    TaskRole,
    TaskType,
)
from plane.atlante.my_work import person_rows
from plane.atlante.phases import apply_template, today
from plane.atlante.project_names import suggest_code
from plane.atlante.tests.conftest import ADMIN, GUEST, MEMBER, create, executors, logged_in, make_project, move
from plane.db.models import (
    FileAsset,
    Issue,
    IssueActivity,
    IssueComment,
    IssueLabel,
    IssueLink,
    Label,
    Module,
    ModuleIssue,
    Notification,
    Project,
    ProjectMember,
    ProjectUserProperty,
    State,
)

ATTACHMENT = FileAsset.EntityTypeContext.ISSUE_ATTACHMENT


def duplicate_url(video, issue):
    return f"{video.atlante}/issues/{issue.id}/duplica/"


def undo_url(project_id, issue_id):
    return f"/api/atlante/workspaces/spazio-prova/projects/{project_id}/issues/{issue_id}/duplica/annulla/"


def lines(issue):
    return list(IssueActivity.objects.filter(issue=issue).order_by("created_at").values_list("comment", flat=True))


def attach(issue, name="storyboard.pdf"):
    return FileAsset.objects.create(
        asset=f"{issue.workspace_id}/prova-{name}",
        attributes={"name": name, "type": "application/pdf", "size": 1200},
        size=1200,
        workspace_id=issue.workspace_id,
        project_id=issue.project_id,
        issue=issue,
        entity_type=ATTACHMENT,
        is_uploaded=True,
    )


@pytest.fixture
def reel(team, video):
    """A reel well into its life: in "In montaggio" with Virginia, with dates, a responsible and reviewers chosen
    on the task, a label, a section, a link, a file, a comment, a sub-task, its cover, a round of the client."""
    member = logged_in(team.membro)
    day = today()
    issue, _ = create(
        member,
        video,
        name="Reel tutorial ricetta",
        priority="urgent",
        description_html="<p>Ricetta delle castagne, 30 secondi.</p>",
    )
    label = Label.objects.create(project=video.project, workspace=team.ws, name="Ricette", color="#EC5F56")
    IssueLabel.objects.create(issue=issue, label=label, project=video.project, workspace=team.ws)
    section = Module.objects.create(project=video.project, workspace=team.ws, name="Autunno")
    ModuleIssue.objects.create(issue=issue, module=section, project=video.project, workspace=team.ws)
    IssueLink.objects.create(
        issue=issue, project=video.project, workspace=team.ws, title="Brief", url="https://esempio.it/brief"
    )
    attach(issue)
    TaskRole.objects.create(issue=issue, role="responsabile", member=video.rick)
    TaskRole.objects.create(issue=issue, role="revisore_interno", member=video.edoardo)
    TaskDate.objects.create(issue=issue, kind="riprese", day=day + timedelta(days=6))
    TaskDate.objects.create(issue=issue, kind="pubblicazione", day=day + timedelta(days=20))
    sub, _ = create(member, video, name="Sottotitoli in inglese", parent_id=str(issue.id))
    issue = move(member, video, issue, "montaggio")
    IssueComment.objects.create(
        issue=issue, project=video.project, workspace=team.ws, comment_html="<p>Musica da cambiare.</p>"
    )
    issue = move(member, video, issue, "revisione_interna")
    issue = move(logged_in(team.admin), video, issue, "montaggio")
    Issue.objects.filter(pk=issue.pk).update(target_date=day + timedelta(days=3))
    return Issue.objects.get(pk=issue.pk)


def copy_of(response):
    assert response.status_code == 201, response.content
    return Issue.objects.select_related("state", "project").get(pk=response.data["id"])


@pytest.mark.contract
@pytest.mark.django_db
def test_the_copy_starts_from_the_first_phase_with_the_people_of_the_roles_and_no_dates(team, video, reel):
    """Controls 1 and 3 of the proposal."""
    assert executors(reel) == {video.virginia.id} and reel.target_date is not None
    last_number = Issue.objects.filter(project=video.project).order_by("-sequence_id").first().sequence_id
    response = logged_in(team.membro).post(duplicate_url(video, reel), {}, format="json")
    copy = copy_of(response)

    # A new task of today: the next code, the title with "(copia)", in the first phase, of who has that phase.
    assert copy.sequence_id == last_number + 1
    assert copy.name == "Reel tutorial ricetta (copia)"
    assert copy.state_id == video.states["script"].id
    assert executors(copy) == {video.giulia.id}
    assert copy.created_by_id == team.membro.id
    assert response.data == {
        "id": str(copy.id),
        "project_id": str(video.project.id),
        "state_id": str(video.states["script"].id),
        "code": f"DLTV-{copy.sequence_id}",
        "name": "Reel tutorial ricetta (copia)",
        "phase": "Script",
        "project_name": None,
        "sub_tasks": response.data["sub_tasks"],
    }
    # On top of its column, also with the order made by hand.
    lowest = Issue.objects.filter(state=copy.state).order_by("sort_order").first()
    assert lowest.id == copy.id

    # No dates: neither the delivery nor the dates of the task.
    assert copy.target_date is None and copy.start_date is None
    assert not TaskDate.objects.filter(issue=copy).exists()

    # What it takes.
    assert copy.priority == "urgent"
    assert copy.description_html == "<p>Ricetta delle castagne, 30 secondi.</p>"
    assert TaskType.objects.get(issue=copy).kind == "video"
    assert list(IssueLabel.objects.filter(issue=copy).values_list("label__name", flat=True)) == ["Ricette"]
    assert list(ModuleIssue.objects.filter(issue=copy).values_list("module__name", flat=True)) == ["Autunno"]
    assert list(IssueLink.objects.filter(issue=copy).values_list("title", "url")) == [
        ("Brief", "https://esempio.it/brief")
    ]
    # The same file, not a second copy of it: a new row that points to the file already stored.
    old, new = FileAsset.objects.get(issue=reel, entity_type=ATTACHMENT), FileAsset.objects.get(issue=copy)
    assert new.id != old.id and new.asset.name == old.asset.name and new.attributes["name"] == "storyboard.pdf"
    assert new.is_uploaded and new.project_id == copy.project_id
    # The responsible chosen on the task; the reviewers are the ones of the project again.
    assert list(TaskRole.objects.filter(issue=copy).values_list("role", "member_id")) == [
        ("responsabile", video.rick.id)
    ]

    # What it leaves: comments, history, reviews, rounds of the client.
    assert not IssueComment.objects.filter(issue=copy).exists()
    assert not InternalReview.objects.filter(issue=copy).exists()
    assert not ClientApproval.objects.filter(issue=copy).exists()
    history = lines(copy)
    assert history[0] == "created the issue"
    assert history[1] == (
        f"ha duplicato DLTV-{reel.sequence_id}: la copia riparte dalla fase Script, senza date. "
        "Commenti e Storico non si copiano."
    )
    assert "Senza consegna: è una copia, le date si rifanno." in history[2]
    assert not any("In montaggio" in line or "Revisione interna" in line for line in history)

    # The sub-tasks are there, all to do: the one made by hand and the cover, made again by the rule (once).
    subs = list(Issue.issue_objects.filter(parent=copy).order_by("created_at"))
    assert sorted(sub.name for sub in subs) == ["Copertina: Reel tutorial ricetta (copia)", "Sottotitoli in inglese"]
    assert sorted(response.data["sub_tasks"]) == sorted(str(sub.id) for sub in subs)
    assert all(sub.state.group not in ("completed", "cancelled") and sub.target_date is None for sub in subs)
    assert TaskType.objects.filter(issue__parent=copy, kind="copertina").count() == 1

    # Who has the first phase is told, as for every new task; who duplicates is not.
    told = Notification.objects.filter(entity_identifier=copy.id)
    assert set(told.values_list("receiver_id", flat=True)) == {video.giulia.id}
    # The task it comes from is as before.
    reel.refresh_from_db()
    assert reel.state_id == video.states["montaggio"].id and reel.name == "Reel tutorial ricetta"
    assert TaskCopy.objects.get(issue=copy).source_id == reel.id


@pytest.mark.contract
@pytest.mark.django_db
def test_annulla_takes_the_copy_away_from_everything(team, video, reel):
    """Control 2: the board, the Home and the notices."""
    member = logged_in(team.membro)
    copy = copy_of(member.post(duplicate_url(video, reel), {}, format="json"))
    made = [copy.id, *Issue.objects.filter(parent=copy).values_list("id", flat=True)]
    assert len(made) == 3
    assert str(copy.id) in {row["id"] for row in person_rows(team.ws, video.giulia, today())}
    assert Notification.objects.filter(entity_identifier__in=made).exists()

    response = member.post(undo_url(video.project.id, copy.id), {}, format="json")
    assert response.status_code == 200, response.content
    assert sorted(response.data["removed"]) == sorted(str(issue_id) for issue_id in made)
    assert not Issue.objects.filter(id__in=made).exists()
    assert not Notification.objects.filter(entity_identifier__in=made).exists()
    assert str(copy.id) not in {row["id"] for row in person_rows(team.ws, video.giulia, today())}
    # As Plane's "Elimina": marked, not erased.
    assert Issue.all_objects.filter(id__in=made, deleted_at__isnull=False).count() == 3
    # The task it comes from is still there, with its own sub-tasks.
    assert Issue.issue_objects.filter(parent=reel).count() == 2
    # A second "Annulla" finds nothing.
    assert member.post(undo_url(video.project.id, copy.id), {}, format="json").status_code == 404


@pytest.mark.contract
@pytest.mark.django_db
def test_annulla_la_copia_is_of_who_made_it_while_nobody_has_worked_on_it(team, video, reel):
    member = logged_in(team.membro)
    copy = copy_of(member.post(duplicate_url(video, reel), {}, format="json"))
    url = undo_url(video.project.id, copy.id)

    # Somebody else of the project, also an admin: no.
    for other in (video.giulia, team.admin):
        response = logged_in(other).post(url, {}, format="json")
        assert response.status_code == 403 and "solo chi l'ha fatta" in response.data["error"]
        assert logged_in(other).get(url).data == {"can": False}
    # A guest of the project and somebody outside: no.
    assert logged_in(team.ospite).post(url, {}, format="json").status_code == 403
    assert logged_in(team.estraneo).post(url, {}, format="json").status_code in (403, 404)
    # A task that is not a copy, and a sub-task made with a copy: no.
    assert member.post(undo_url(video.project.id, reel.id), {}, format="json").status_code == 400
    sub = Issue.objects.filter(parent=copy).first()
    assert member.post(undo_url(video.project.id, sub.id), {}, format="json").status_code == 400
    assert Issue.objects.filter(pk=copy.pk).exists()

    # Somebody has already worked on it: it is a task like the others.
    comment = IssueComment.objects.create(
        issue=copy, project=video.project, workspace=team.ws, comment_html="<p>La prendo io.</p>"
    )
    assert member.get(url).data == {"can": False}  # the comment wrote it down: the menu no longer offers it
    response = member.post(url, {}, format="json")
    assert response.status_code == 400 and "già lavorato" in response.data["error"]
    comment.delete()

    # No limit of time (Rick, 15 November): days later, who made it can still take it away, if nobody worked on it.
    TaskCopy.objects.filter(issue=copy).update(created_at=timezone.now() - timedelta(days=9), used_at=None)
    assert member.get(url).data == {"can": True}
    assert logged_in(video.giulia).get(url).data == {"can": False}
    assert member.post(url, {}, format="json").status_code == 200
    assert not Issue.objects.filter(pk=copy.pk).exists()

@pytest.mark.contract
@pytest.mark.django_db
def test_who_can_duplicate_a_task_and_what_the_request_cannot_change(team, video, reel):
    url = duplicate_url(video, reel)
    count = Issue.objects.count()
    # Guests of the project and people outside it cannot, neither see the list of the other projects.
    for nobody in (team.ospite, team.estraneo):
        assert logged_in(nobody).post(url, {}, format="json").status_code == 403
        assert logged_in(nobody).get(url).status_code == 403
    assert Issue.objects.count() == count
    # A task of another project behind the address of this one: not found.
    other, _ = make_project(team.ws, "ALTR", [(team.membro, MEMBER)])
    wrong = f"/api/atlante/workspaces/spazio-prova/projects/{other.id}/issues/{reel.id}/duplica/"
    assert logged_in(team.membro).post(wrong, {}, format="json").status_code == 404

    # Fields in more are not read: the copy is always a new task in the first phase, of the roles, without dates.
    response = logged_in(team.membro).post(
        url,
        {
            "name": "Titolo scelto da fuori",
            "state_id": str(video.states["fatto"].id),
            "assignee_ids": [str(team.admin.id)],
            "target_date": "2030-01-01",
            "priority": "low",
            "created_by": str(team.admin.id),
            "project_id": str(other.id),
        },
        format="json",
    )
    copy = copy_of(response)
    assert copy.name == "Reel tutorial ricetta (copia)" and copy.project_id == video.project.id
    assert copy.state_id == video.states["script"].id and executors(copy) == {video.giulia.id}
    assert copy.target_date is None and copy.priority == "urgent" and copy.created_by_id == team.membro.id


@pytest.fixture
def other_projects(team, video):
    """A second Video project of the member, with its own social media manager; a Post project; a Video project the
    member is not in; an archived Video project."""
    made = {}
    for code, template, members in (
        ("GMPV", "video", [(team.admin, ADMIN), (team.membro, MEMBER), (video.edoardo, MEMBER)]),
        ("ALBS", "post", [(team.admin, ADMIN), (team.membro, MEMBER)]),
        ("BTMV", "video", [(team.admin, ADMIN), (video.edoardo, MEMBER)]),
        ("VCCH", "video", [(team.admin, ADMIN), (team.membro, MEMBER)]),
        ("OSPT", "video", [(team.admin, ADMIN), (team.membro, GUEST)]),
    ):
        project, _ = make_project(team.ws, code, members)
        apply_template(project, template)
        made[code] = project
    ProjectRole.objects.create(project=made["GMPV"], role="social_media_manager", member=video.edoardo)
    Project.objects.filter(pk=made["VCCH"].pk).update(archived_at=timezone.now())
    return made


@pytest.mark.contract
@pytest.mark.django_db
def test_in_another_project_only_the_same_kind_of_work_where_the_person_can_create(team, video, reel, other_projects):
    """Control 4."""
    member = logged_in(team.membro)
    url = duplicate_url(video, reel)
    answer = member.get(url).data
    assert answer["kind"] == "Video"
    listed = answer["projects"]
    assert [project["identifier"] for project in listed] == ["GMPV"]

    target = other_projects["GMPV"]
    Label.objects.create(project=target, workspace=team.ws, name="ricette", color="#000000")
    response = member.post(url, {"progetto": str(target.id)}, format="json")
    copy = copy_of(response)
    assert copy.project_id == target.id and copy.state.name == "Script"
    assert response.data["project_name"] == "Progetto GMPV" and response.data["code"] == f"GMPV-{copy.sequence_id}"
    # The people of the roles of that project.
    assert executors(copy) == {video.edoardo.id}
    # The responsible chosen on the task is not of that project: its Account decides, as for every task.
    assert not TaskRole.objects.filter(issue=copy).exists()
    # The label with the same name there; the section does not exist there.
    assert list(IssueLabel.objects.filter(issue=copy).values_list("label__project_id", flat=True)) == [target.id]
    assert not ModuleIssue.objects.filter(issue=copy).exists()
    assert FileAsset.objects.get(issue=copy).project_id == target.id
    # The history names the task by its code only: a guest of that project does not read the name of the other one.
    assert lines(copy)[1].startswith(f"ha duplicato DLTV-{reel.sequence_id}: la copia riparte dalla fase Script")
    assert "Progetto DLTV" not in " ".join(lines(copy))

    # Not in a project of another kind of work, nor where the person is a guest or not a member, nor archived.
    count = Issue.objects.count()
    for code in ("ALBS", "BTMV", "VCCH", "OSPT"):
        refused = member.post(url, {"progetto": str(other_projects[code].id)}, format="json")
        assert refused.status_code == 403, code
    assert member.post(url, {"progetto": "non-un-id"}, format="json").status_code == 403
    # A project of another workspace, also for somebody who is in it.
    elsewhere, _ = make_project(team.other, "FUOR", [(team.estraneo, ADMIN), (team.membro, MEMBER)])
    apply_template(elsewhere, "video")
    assert member.post(url, {"progetto": str(elsewhere.id)}, format="json").status_code == 403
    # Somebody taken out of the project of arrival: no more.
    ProjectMember.objects.filter(project=target, member=team.membro).update(is_active=False)
    assert member.get(url).data["projects"] == []
    assert member.post(url, {"progetto": str(target.id)}, format="json").status_code == 403
    assert Issue.objects.count() == count


# The project


def project_url(team, project):
    return f"{team.base}/projects/{project.id}/duplica/"


@pytest.fixture
def brand(team, video):
    """A Brand project with the phases as the admins left them, people, a guest, a client, sections, labels, open
    and done tasks."""
    project, _ = make_project(
        team.ws,
        "GMPB",
        [
            (team.admin, ADMIN),
            (team.membro, MEMBER),
            (video.davide, MEMBER),
            (video.edoardo, MEMBER),
            (team.ospite, GUEST),
        ],
    )
    Project.objects.filter(pk=project.pk).update(name="Gamma Palestre · Brand", module_view=True)
    project.refresh_from_db()
    apply_template(project, "brand")
    ProjectRole.objects.create(project=project, role="account", member=video.davide)
    ProjectRole.objects.create(project=project, role="grafico", member=video.edoardo)
    client = Client.objects.create(workspace=team.ws, name="Gamma Palestre", code="GMPL")
    ProjectClient.objects.create(project=project, client=client, workspace=team.ws)
    states = {b.phase: b.state for b in PhaseBinding.objects.filter(project=project).select_related("state")}
    State.objects.filter(pk=states["logo"].pk).update(name="Logo e colori", color="#123456")
    section = Module.objects.create(project=project, workspace=team.ws, name="Immagine coordinata")
    label = Label.objects.create(project=project, workspace=team.ws, name="Stampa", color="#EC5F56")
    day = today()
    opened = []
    for index, phase in enumerate(("logo", "logo", "coordinata", "asset")):
        issue = Issue.objects.create(
            project=project,
            workspace=team.ws,
            name=f"Lavoro aperto {index + 1}",
            state=states[phase],
            target_date=day + timedelta(days=index + 2),
        )
        opened.append(issue)
    IssueLabel.objects.create(issue=opened[0], label=label, project=project, workspace=team.ws)
    ModuleIssue.objects.create(issue=opened[0], module=section, project=project, workspace=team.ws)
    for index in range(3):
        Issue.objects.create(project=project, workspace=team.ws, name=f"Lavoro fatto {index + 1}", state=states["fatto"])
    Issue.objects.create(project=project, workspace=team.ws, name="Lavoro annullato", state=states["annullato"])
    return project


@pytest.mark.contract
@pytest.mark.django_db
def test_the_window_of_duplica_progetto(team, video, brand):
    form = logged_in(team.membro).get(project_url(team, brand)).data
    assert form["source"] == {"id": str(brand.id), "name": "Gamma Palestre · Brand"}
    assert form["template"] == "Brand"
    assert form["name"] == "Gamma Palestre · Brand (copia)"
    assert form["client_id"] == str(Client.objects.get(name="Gamma Palestre").id)
    # The rule of 4 November: the first four consonants, with a number when the code is taken.
    assert form["code"] == suggest_code(team.ws.id, "Gamma Palestre · Brand (copia)") == "GMMP"
    make_project(team.ws, "GMMP", [(team.admin, ADMIN)])
    assert logged_in(team.membro).get(project_url(team, brand)).data["code"] == "GMMP2"
    assert form["has_account"] is True
    assert {(role["name"], tuple(role["people"])) for role in form["roles"]} == {
        ("Account", ("Davide",)),
        ("Grafico", ("Edoardo",)),
    }
    assert (form["sections"], form["labels"], form["open_tasks"]) == (1, 1, 4)


@pytest.mark.contract
@pytest.mark.django_db
def test_duplica_progetto_with_the_open_tasks(team, video, brand):
    """Control 5: the open tasks restart from the first phase, without dates; the done ones are not there."""
    member = logged_in(team.membro)
    notices = Notification.objects.count()
    seen = ProjectUserProperty.objects.get(project=brand, user=video.davide)
    seen.display_filters = {**seen.display_filters, "layout": "list", "order_by": "sort_order"}
    seen.save()
    response = member.post(
        project_url(team, brand),
        {
            "nome": "Gamma Palestre · Brand 2027",
            "codice": "gmb27",
            "cliente": str(Client.objects.get(name="Gamma Palestre").id),
            "ruoli": True,
            "sezioni": True,
            "etichette": True,
            "task": True,
        },
        format="json",
    )
    assert response.status_code == 201, response.content
    assert response.data["name"] == "Gamma Palestre · Brand 2027" and response.data["identifier"] == "GMB27"
    assert response.data["tasks"] == 4
    new = Project.objects.get(pk=response.data["id"])

    # The same template, with the phases as the admins left them.
    assert ProjectTemplate.objects.get(project=new).template == "brand"
    old_states = list(State.objects.filter(project=brand).order_by("sequence").values_list("name", "color", "group"))
    new_states = list(State.objects.filter(project=new).order_by("sequence").values_list("name", "color", "group"))
    assert new_states == old_states and ("Logo e colori", "#123456", "started") in new_states
    assert PhaseBinding.objects.filter(project=new).count() == PhaseBinding.objects.filter(project=brand).count()
    first = State.objects.get(project=new, default=True)
    assert first.name == "Call di brief"

    # Roles and people: the team with its roles; who duplicates is an admin; the guest is not copied.
    members = dict(ProjectMember.objects.filter(project=new, is_active=True).values_list("member_id", "role"))
    assert members[team.membro.id] == ADMIN
    assert members[video.davide.id] == MEMBER and members[video.edoardo.id] == MEMBER
    assert team.ospite.id not in members
    assert set(ProjectRole.objects.filter(project=new).values_list("role", "member_id")) == {
        ("account", video.davide.id),
        ("grafico", video.edoardo.id),
    }
    assert ProjectClient.objects.get(project=new).client.name == "Gamma Palestre"
    assert list(Module.objects.filter(project=new).values_list("name", flat=True)) == ["Immagine coordinata"]
    assert list(Label.objects.filter(project=new).values_list("name", "color")) == [("Stampa", "#EC5F56")]
    assert new.module_view is True

    # The four open tasks, with the same titles, in the first phase, without dates, of who has that phase.
    tasks = list(Issue.issue_objects.filter(project=new).order_by("sequence_id"))
    assert [task.name for task in tasks] == [f"Lavoro aperto {number}" for number in range(1, 5)]
    assert all(task.state_id == first.id and task.target_date is None for task in tasks)
    assert all(executors(task) == {video.davide.id} for task in tasks)
    assert list(IssueLabel.objects.filter(issue=tasks[0]).values_list("label__project_id", flat=True)) == [new.id]
    assert list(ModuleIssue.objects.filter(issue=tasks[0]).values_list("module__project_id", flat=True)) == [new.id]
    # Nobody is told task by task.
    assert Notification.objects.count() == notices
    # They are the tasks of a new project, not copies to take away one by one: no "Annulla la copia" in their menu.
    assert not TaskCopy.objects.filter(issue__in=tasks, used_at__isnull=True).exists()
    assert member.get(undo_url(new.id, tasks[0].id)).data == {"can": False}
    assert member.post(undo_url(new.id, tasks[0].id), {}, format="json").status_code == 400
    # The new project opens on its board, for who made it and for the people brought along (prova del 15 novembre,
    # segnalazione 3: it opened on the list); what a person chose to see in the other project is kept.
    views = {
        row.user_id: row.display_filters
        for row in ProjectUserProperty.objects.filter(project=new)
    }
    assert set(views) == set(members)
    assert all((view["layout"], view["group_by"]) == ("kanban", "state") for view in views.values())
    assert views[video.davide.id]["order_by"] == "sort_order" and views[team.membro.id]["order_by"] == "-created_at"
    # The project it comes from is as before.
    assert Issue.issue_objects.filter(project=brand).count() == 8
    assert Issue.issue_objects.filter(project=brand, target_date__isnull=False).count() == 4


@pytest.mark.contract
@pytest.mark.django_db
def test_duplica_progetto_without_roles_wants_the_account(team, video, brand):
    """Control 6, on the server too: without "Ruoli e persone" and without an Account nothing is made."""
    member = logged_in(team.membro)
    count = Project.objects.count()
    body = {"nome": "Brand senza squadra", "codice": "BRSS", "ruoli": False, "sezioni": False, "etichette": False}
    response = member.post(project_url(team, brand), body, format="json")
    assert response.status_code == 400
    assert response.data["errors"] == {"account": "Scegli l'Account del progetto: è il responsabile delle task."}
    # A guest of the workspace cannot be the Account.
    response = member.post(project_url(team, brand), {**body, "account": str(team.ospite.id)}, format="json")
    assert response.data["errors"] == {"account": "L'Account deve essere una persona del team, non un ospite."}
    assert Project.objects.count() == count

    response = member.post(project_url(team, brand), {**body, "account": str(video.giulia.id)}, format="json")
    assert response.status_code == 201, response.content
    new = Project.objects.get(pk=response.data["id"])
    assert response.data["tasks"] == 0 and not Issue.objects.filter(project=new).exists()
    assert set(ProjectMember.objects.filter(project=new).values_list("member_id", flat=True)) == {
        team.membro.id,
        video.giulia.id,
    }
    assert list(ProjectRole.objects.filter(project=new).values_list("role", "member_id")) == [
        ("account", video.giulia.id)
    ]
    # No client was sent: the new project has none. No sections, no labels.
    assert not ProjectClient.objects.filter(project=new).exists()
    assert not Module.objects.filter(project=new).exists() and not Label.objects.filter(project=new).exists()

    # A project that has no Account wants one also with "Ruoli e persone" on.
    ProjectRole.objects.filter(project=brand, role="account").delete()
    assert member.get(project_url(team, brand)).data["has_account"] is False
    response = member.post(project_url(team, brand), {"nome": "Brand tre", "codice": "BRT3", "ruoli": True}, format="json")
    assert response.status_code == 400 and list(response.data["errors"]) == ["account"]


@pytest.mark.contract
@pytest.mark.django_db
def test_duplica_progetto_checks_name_code_and_client(team, video, brand):
    member = logged_in(team.membro)
    count = Project.objects.count()

    def errors(**body):
        response = member.post(project_url(team, brand), {"nome": "Nuovo", "codice": "NV1", **body}, format="json")
        assert response.status_code == 400, response.content
        return response.data["errors"]

    assert errors(nome="  ") == {"nome": "Scrivi il nome del progetto."}
    assert errors(nome="Gamma Palestre · Brand") == {"nome": "C'è già un progetto con questo nome."}
    assert "non può contenere" in errors(nome="<b>Brand</b>")["nome"]
    assert errors(codice="") == {"codice": "Scrivi il codice del progetto."}
    assert errors(codice="gmpb") == {"codice": "Questo codice è già di un altro progetto: deve essere unico."}
    assert errors(codice="DLTV") == {"codice": "Questo codice è già di un altro progetto: deve essere unico."}
    assert errors(codice="GM PB") == {"codice": "Nel codice vanno solo lettere e numeri, senza spazi."}
    assert "troppo lungo" in errors(codice="ABCDEFGHIJKLM")["codice"]
    assert errors(cliente="non-un-id") == {"cliente": "Cliente non trovato."}
    elsewhere = Client.objects.create(workspace=team.other, name="Di un altro spazio", code="ALTR")
    assert errors(cliente=str(elsewhere.id)) == {"cliente": "Cliente non trovato."}
    assert Project.objects.count() == count


@pytest.mark.contract
@pytest.mark.django_db
def test_who_can_duplicate_a_project_and_what_the_request_cannot_change(team, video, brand):
    url = project_url(team, brand)
    body = {"nome": "Copia non permessa", "codice": "CNP"}
    count = Project.objects.count()
    # A guest of the workspace cannot create projects; somebody of another workspace sees nothing.
    for nobody in (team.ospite, team.estraneo):
        assert logged_in(nobody).get(url).status_code == 403
        assert logged_in(nobody).post(url, body, format="json").status_code == 403
    # A member of the workspace who is not in the project does not find it.
    assert logged_in(video.giulia).get(url).status_code == 404
    assert logged_in(video.giulia).post(url, body, format="json").status_code == 404
    # An archived project is not duplicated.
    Project.objects.filter(pk=brand.pk).update(archived_at=timezone.now())
    assert logged_in(team.membro).post(url, body, format="json").status_code == 404
    Project.objects.filter(pk=brand.pk).update(archived_at=None)
    assert Project.objects.count() == count

    # Fields in more are not read.
    response = logged_in(team.membro).post(
        url,
        {
            **body,
            "workspace": str(team.other.id),
            "workspace_id": str(team.other.id),
            "created_by": str(team.admin.id),
            "network": 0,
            "members": [{"member_id": str(team.estraneo.id), "role": ADMIN}],
            "template": "video",
            "archived_at": "2020-01-01",
        },
        format="json",
    )
    assert response.status_code == 201, response.content
    new = Project.objects.get(pk=response.data["id"])
    assert new.workspace_id == team.ws.id and new.created_by_id == team.membro.id and new.archived_at is None
    assert new.network == brand.network and ProjectTemplate.objects.get(project=new).template == "brand"
    assert not ProjectMember.objects.filter(project=new, member=team.estraneo).exists()
    # "Task aperte" is off unless asked.
    assert response.data["tasks"] == 0


@pytest.mark.contract
@pytest.mark.django_db
@pytest.mark.parametrize("network", [0, 2])
def test_duplica_progetto_keeps_the_rete_of_the_project_it_starts_from(team, video, brand, network):
    """The "Rete" of the settings (giro veloce of 16 November): a private project stays private in its copy, a public
    one stays public, whatever the request says. Private: only its people see it, in the list and by its address."""
    Project.objects.filter(pk=brand.pk).update(network=network)
    response = logged_in(team.membro).post(
        project_url(team, brand),
        {"nome": "Brand, la copia", "codice": "BRCP", "ruoli": True, "network": 2 - network},
        format="json",
    )
    assert response.status_code == 201, response.content
    new = Project.objects.get(pk=response.data["id"])
    assert new.network == network
    # Giulia is in the workspace but not in the project: she finds the copy only if the project it comes from was
    # open to everybody.
    rows = logged_in(video.giulia).get("/api/workspaces/spazio-prova/projects/details/").data
    listed = {str(row["id"]) for row in rows}
    assert (str(new.id) in listed) is (network == 2)
    assert (str(brand.id) in listed) is (network == 2)


@pytest.mark.django_db
def test_annulla_never_takes_away_a_task_that_was_not_made_with_the_copy(team, video, reel):
    """Security reviewer, pezzo 8 (medium): a member cannot delete the task of a colleague in Plane; with "Annulla"
    they could, by putting it under a copy just made. Annulla takes away only what Duplica made, and refuses when
    anything else is under the copy."""
    member = logged_in(team.membro)
    of_a_colleague, _ = create(logged_in(video.giulia), video, name="La task di Giulia")
    copy = copy_of(member.post(duplicate_url(video, reel), {}, format="json"))
    made = {copy.id, *Issue.objects.filter(parent=copy).values_list("id", flat=True)}
    assert set(TaskCopy.objects.filter(issue_id__in=made).values_list("issue_id", flat=True)) == made
    # The member puts the task of the colleague under the copy, then presses Annulla.
    response = member.patch(f"{video.base}/issues/{of_a_colleague.id}/", {"parent_id": str(copy.id)}, format="json")
    assert response.status_code == 204, response.content
    response = member.post(undo_url(video.project.id, copy.id), {}, format="json")
    assert response.status_code == 400 and "già lavorato" in response.data["error"]
    assert Issue.objects.filter(pk=of_a_colleague.pk).exists() and Issue.objects.filter(pk=copy.pk).exists()

    # A sub-task of the copy taken away from it, or moved on: somebody is working, nothing goes away.
    Issue.objects.filter(pk=of_a_colleague.pk).update(parent=None)
    sub = Issue.objects.filter(parent=copy, name="Sottotitoli in inglese").get()
    move(logged_in(video.giulia), video, sub, "montaggio")
    response = member.post(undo_url(video.project.id, copy.id), {}, format="json")
    assert response.status_code == 400 and Issue.objects.filter(pk=sub.pk).exists()


@pytest.mark.contract
@pytest.mark.django_db
def test_an_admin_of_the_workspace_who_is_a_guest_of_the_project_cannot_duplicate_from_it(team, video, reel, other_projects):
    """Security reviewer, pezzo 8: Plane lets the admin of the workspace through a project where they are a guest;
    Duplica takes somebody of the team of the project the task is in. And who was taken out of it: no more."""
    ProjectMember.objects.filter(project=video.project, member=team.admin).update(role=GUEST)
    admin = logged_in(team.admin)
    url = duplicate_url(video, reel)
    count = Issue.objects.count()
    assert admin.get(url).status_code == 403
    assert admin.post(url, {}, format="json").status_code == 403
    assert admin.post(url, {"progetto": str(other_projects["GMPV"].id)}, format="json").status_code == 403
    ProjectMember.objects.filter(project=video.project, member=team.membro).update(is_active=False)
    assert logged_in(team.membro).post(url, {}, format="json").status_code == 403
    assert Issue.objects.count() == count


@pytest.mark.contract
@pytest.mark.django_db
def test_the_copy_of_a_task_has_a_limit_at_every_depth(team, video, reel, monkeypatch):
    """Security reviewer, pezzo 8: one request cannot make tasks without end, whatever the depth of the sub-tasks."""
    member = logged_in(team.membro)
    sub = Issue.objects.filter(parent=reel, name="Sottotitoli in inglese").get()
    for index in range(3):
        create(member, video, name=f"Sotto-sotto-task {index + 1}", parent_id=str(sub.id))
    count = Issue.objects.count()
    monkeypatch.setattr(duplicate, "MAX_SUB_TASKS", 3)  # the task, its sub-task and two of the three under it
    response = member.post(duplicate_url(video, reel), {}, format="json")
    assert response.status_code == 400 and "troppe task" in response.data["error"]
    assert Issue.objects.count() == count  # nothing is left half made
    monkeypatch.setattr(duplicate, "MAX_SUB_TASKS", 100)
    copy = copy_of(member.post(duplicate_url(video, reel), {}, format="json"))
    copied_sub = Issue.objects.get(parent=copy, name="Sottotitoli in inglese")
    assert Issue.objects.filter(parent=copied_sub).count() == 3


@pytest.mark.contract
@pytest.mark.django_db
def test_duplica_progetto_copies_only_the_team_and_its_own_image(team, video, brand):
    """Security reviewer, pezzo 8: a person no longer active in the workspace and a bot are not brought along; the
    Account must be of this workspace; the image of the new project is a row of its own for the same file."""
    from plane.db.models import WorkspaceMember

    gone = video.edoardo
    WorkspaceMember.objects.filter(workspace=team.ws, member=gone).update(is_active=False)
    bot = video.rick
    bot.is_bot = True
    bot.save(update_fields=["is_bot"])
    ProjectMember.objects.create(project=brand, member=bot, role=MEMBER, workspace=team.ws)
    cover = FileAsset.objects.create(
        asset=f"{team.ws.id}/copertina-brand.png",
        attributes={"name": "copertina-brand.png", "type": "image/png", "size": 900},
        size=900,
        workspace=team.ws,
        project=brand,
        entity_type=FileAsset.EntityTypeContext.PROJECT_COVER,
        is_uploaded=True,
    )
    logo = {"in_use": "emoji", "emoji": {"value": "127912", "url": ""}}
    Project.objects.filter(pk=brand.pk).update(cover_image_asset=cover, logo_props=logo, emoji="127912")
    member = logged_in(team.membro)
    body = {"nome": "Brand con la sua immagine", "codice": "BRIM", "ruoli": True, "task": True}

    response = member.post(project_url(team, brand), body, format="json")
    assert response.status_code == 201, response.content
    new = Project.objects.get(pk=response.data["id"])
    people = set(ProjectMember.objects.filter(project=new).values_list("member_id", flat=True))
    assert gone.id not in people and bot.id not in people and team.ospite.id not in people
    assert not ProjectRole.objects.filter(project=new, member=gone).exists()  # he was the "grafico"
    # Its own row for the same file: changing the image of one project leaves the other alone.
    assert new.cover_image_asset_id not in (None, cover.id)
    assert new.cover_image_asset.asset.name == cover.asset.name and new.cover_image_asset.project_id == new.id
    brand.refresh_from_db()
    assert brand.cover_image_asset_id == cover.id
    # The small picture of the project (Plane's emoji or icon) comes along too.
    assert new.logo_props == logo and new.emoji == "127912"

    # A project with one of Plane's photos (an address, not a file), and "Etichette e immagine" on: the same photo.
    # With it off: no photo. (Prova del 15 novembre, segnalazione 4: Gamma Palestre · Brand has no image of its own,
    # so its copy had none either; here the project surely has one.)
    photo = "https://images.esempio.it/foto-di-plane.jpg"
    Project.objects.filter(pk=brand.pk).update(cover_image_asset=None, cover_image=photo)
    with_image = member.post(project_url(team, brand), {"nome": "Con la foto", "codice": "CNFT", "etichette": True}, format="json")
    without = member.post(project_url(team, brand), {"nome": "Senza la foto", "codice": "SNFT", "etichette": False}, format="json")
    assert Project.objects.get(pk=with_image.data["id"]).cover_image == photo
    assert not Project.objects.get(pk=without.data["id"]).cover_image
    assert Project.objects.get(pk=without.data["id"]).logo_props == logo

    # The Account of another workspace is refused.
    refused = member.post(
        project_url(team, brand),
        {"nome": "Brand di fuori", "codice": "BRFU", "ruoli": False, "account": str(team.estraneo.id)},
        format="json",
    )
    assert refused.status_code == 400 and list(refused.data["errors"]) == ["account"]


@pytest.mark.contract
@pytest.mark.django_db
def test_the_lists_say_which_copies_can_still_be_taken_away_and_by_whom(team, video, reel):
    """Rick, 15 November: "Annulla la copia" is in the menu of the copy, only for who made it and while nobody has
    worked on it. Every task of the lists says who made it as a copy still untouched; a task that is not a copy, a
    sub-task made with one, and a copy somebody worked on say nothing."""
    member = logged_in(team.membro)
    copy = copy_of(member.post(duplicate_url(video, reel), {}, format="json"))
    sub = Issue.objects.filter(parent=copy, name="Sottotitoli in inglese").get()

    def marks(client):
        response = client.get(f"{video.base}/issues/?per_page=100")
        assert response.status_code == 200, response.content
        rows = response.data["results"] if isinstance(response.data, dict) else response.data
        return {str(row["id"]): row.get("atlante_copy_by") for row in rows}

    for viewer in (member, logged_in(video.giulia)):  # everybody reads the same: the interface compares with who looks
        seen = marks(viewer)
        assert str(seen[str(copy.id)]) == str(team.membro.id)
        assert seen[str(reel.id)] is None and seen[str(sub.id)] is None
    # A guest of the project cannot ask whether it can be undone, nor undo it.
    url = undo_url(video.project.id, copy.id)
    assert logged_in(team.ospite).get(url).status_code == 403
    # Giulia, who has the first phase, moves it on: from now on it is a task like the others, for everybody.
    move(logged_in(video.giulia), video, copy, "approvazione_script")
    assert marks(member)[str(copy.id)] is None
    assert member.get(url).data == {"can": False}
    response = member.post(url, {}, format="json")
    assert response.status_code == 400 and "già lavorato" in response.data["error"]
    assert Issue.objects.filter(pk=copy.pk).exists()


@pytest.mark.contract
@pytest.mark.django_db
def test_work_on_a_sub_task_of_the_copy_counts_too(team, video, reel):
    """A comment on a sub-task made with the copy, or a sub-task moved on: somebody is working on it."""
    member = logged_in(team.membro)
    copy = copy_of(member.post(duplicate_url(video, reel), {}, format="json"))
    url = undo_url(video.project.id, copy.id)
    assert member.get(url).data == {"can": True}
    sub = Issue.objects.filter(parent=copy, name="Sottotitoli in inglese").get()
    IssueComment.objects.create(issue=sub, project=video.project, workspace=team.ws, comment_html="<p>Li faccio io.</p>")
    assert member.get(url).data == {"can": False}
    assert member.post(url, {}, format="json").status_code == 400


@pytest.mark.contract
@pytest.mark.django_db
def test_the_work_of_somebody_else_on_the_copy_is_never_taken_away(team, video, reel):
    """Without the limit of two minutes (Rick, 15 November) a copy can be taken away days later: never when
    somebody else has put work in it meanwhile. Who made it can still give it its title."""
    member, giulia = logged_in(team.membro), logged_in(video.giulia)
    url = duplicate_url(video, reel)

    def fresh():
        copy = copy_of(member.post(url, {}, format="json"))
        return copy, undo_url(video.project.id, copy.id)

    # Who made it changes its title ("Apri", the title ready to change): still theirs to take away.
    copy, undo = fresh()
    assert member.patch(f"{video.base}/issues/{copy.id}/", {"name": "Reel ricetta di Natale"}, format="json").status_code == 204
    assert member.get(undo).data == {"can": True}
    assert member.post(undo, {}, format="json").status_code == 200

    # Somebody else changes the title, the description, a date, the urgency: their work.
    for change in ({"name": "Lo prendo io"}, {"description_html": "<p>Brief nuovo.</p>"}, {"priority": "high"}):
        copy, undo = fresh()
        assert giulia.patch(f"{video.base}/issues/{copy.id}/", change, format="json").status_code == 204
        assert member.get(undo).data == {"can": False}, change
        assert member.post(undo, {}, format="json").status_code == 400
        assert Issue.objects.filter(pk=copy.pk).exists()

    # A link or a file added by somebody else.
    from crum import impersonate

    copy, undo = fresh()
    with impersonate(video.giulia):
        IssueLink.objects.create(issue=copy, project=video.project, workspace=team.ws, url="https://esempio.it/x")
    assert member.get(undo).data == {"can": False}
    copy, undo = fresh()
    with impersonate(video.giulia):
        attach(copy, "girato.mov")
    assert member.get(undo).data == {"can": False}
    # The same things done by who made the copy do not count.
    copy, undo = fresh()
    with impersonate(team.membro):
        attach(copy, "appunti.pdf")
        IssueLink.objects.create(issue=copy, project=video.project, workspace=team.ws, url="https://esempio.it/y")
    assert member.get(undo).data == {"can": True}
    assert member.post(undo, {}, format="json").status_code == 200


@pytest.mark.contract
@pytest.mark.django_db
def test_the_choices_of_the_sheet_made_by_somebody_else_are_work_on_the_copy(team, video, reel):
    """Security reviewer, giro 2: the responsible, the people of a role and the dates chosen from the sheet do not
    pass through the save of the task. Chosen by somebody else they are their work: the copy stays. Chosen by who
    made the copy, it is still theirs to take away."""
    member, giulia = logged_in(team.membro), logged_in(video.giulia)
    url = duplicate_url(video, reel)
    day = (timezone.localdate() + timedelta(days=20)).isoformat()

    for choice in ({"responsabile": str(video.giulia.id)}, {"pubblicazione": day}):
        copy = copy_of(member.post(url, {}, format="json"))
        undo = undo_url(video.project.id, copy.id)
        choices = f"{video.atlante}/issues/{copy.id}/scelte/"
        assert giulia.patch(choices, choice, format="json").status_code == 200, choice
        assert member.get(undo).data == {"can": False}, choice
        assert member.post(undo, {}, format="json").status_code == 400
        assert Issue.objects.filter(pk=copy.pk).exists()

        copy = copy_of(member.post(url, {}, format="json"))
        undo = undo_url(video.project.id, copy.id)
        choices = f"{video.atlante}/issues/{copy.id}/scelte/"
        assert member.patch(choices, choice, format="json").status_code == 200, choice
        assert member.get(undo).data == {"can": True}, choice
        assert member.post(undo, {}, format="json").status_code == 200


@pytest.mark.contract
@pytest.mark.django_db
def test_a_line_of_the_history_written_by_somebody_else_keeps_the_copy(team, video, reel):
    """What Plane writes without saving the task (dates moved together on a calendar, a section, a relation) leaves
    a line in the history: of somebody else, the copy stays, also when nothing had written it down before the
    click. The lines of who made the copy and of the automatic rules do not count."""
    member = logged_in(team.membro)
    copy = copy_of(member.post(duplicate_url(video, reel), {}, format="json"))
    undo = undo_url(video.project.id, copy.id)
    line = {"issue": copy, "project": video.project, "workspace": team.ws, "verb": "updated", "field": "target_date"}
    IssueActivity.objects.create(actor=team.membro, **line)
    assert member.get(undo).data == {"can": True}
    IssueActivity.objects.create(actor=video.giulia, **line)
    assert TaskCopy.objects.get(issue=copy).used_at is None
    assert member.post(undo, {}, format="json").status_code == 400
    assert Issue.objects.filter(pk=copy.pk).exists()
    # Written down at the refused click: the menu stops offering it.
    assert TaskCopy.objects.get(issue=copy).used_at is not None
    assert member.get(undo).data == {"can": False}



@pytest.mark.contract
@pytest.mark.django_db
def test_a_file_of_a_task_not_saved_yet_is_not_work_on_a_copy(team, video):
    """An image pasted in the description of a task that does not exist yet arrives with an empty identifier: the
    file stays unbound and the upload goes through (the check of the copies used to look for the task "")."""
    from unittest.mock import patch

    payload = {
        "name": "image.png",
        "type": "image/png",
        "size": 100,
        "entity_type": FileAsset.EntityTypeContext.ISSUE_DESCRIPTION,
        "entity_identifier": "",
    }
    with patch("plane.app.views.asset.v2.S3Storage") as storage:
        storage.return_value.generate_presigned_post.return_value = {}
        response = logged_in(team.membro).post(
            f"/api/assets/v2/workspaces/{team.ws.slug}/projects/{video.project.id}/", payload, format="json"
        )
    assert response.status_code == 200, response.data
    assert FileAsset.objects.get(id=response.data["asset_id"]).issue_id is None
