# Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Bacheca di reparto "Produzione video" and the views of the Sfera (compito 03, pezzo 9;
docs/proposta-bacheca-di-reparto.md of zeta3-progetti): the Board by phase, "Scegli editor e urgenza", the saved
views with who sees, changes and takes them away, and the projects a task made from a view can go to.

The day of the example is a still clock (Tuesday 27 October 2026): no date here is compared with the real one."""

import json
from datetime import date

import pytest
from crum import impersonate

from plane.atlante import example_day
from plane.atlante.home import asks_panel
from plane.atlante.models import PhaseBinding, ProjectRole, ProjectTemplate, SferaView, TaskRole, TaskType
from plane.atlante.notifications_page import notifications_payload, unread_counts
from plane.atlante.phases import apply_template, as_on, today
from plane.atlante.sfera_views import DEFAULTS
from plane.db.models import Issue, IssueView, Notification, Project, ProjectMember, State, UserFavorite

from .conftest import ADMIN, GUEST, MEMBER, create, logged_in, make_project, move

TUESDAY = date(2026, 10, 27)
BASE = "/api/atlante/workspaces/spazio-prova"
VIEWS = f"{BASE}/sfera/viste/"
PLANE_VIEWS = "/api/workspaces/spazio-prova/views/"
VIDEO_PATH = [
    "script",
    "approvazione_script",
    "da_girare",
    "girato",
    "montaggio",
    "grafica_copertina",
    "revisione_interna",
    "approvazione_cliente",
    "pubblicazione",
    "fatto",
]
PRODUZIONE_VIDEO = {
    "name": "Produzione video",
    "access": "sfera",
    "settings": {
        "layout": "bacheca",
        "columns": "fasi",
        "rows": "persona",
        "workType": "video",
        "closedPhases": ["script", "approvazione_script", "approvazione_cliente", "pubblicazione", "fatto"],
    },
}


@pytest.fixture
def day(team):
    people = example_day.build(team.ws, TUESDAY)
    with as_on(TUESDAY):
        yield people


@pytest.fixture
def coordinators(team, video):
    """Who sees the Sfera in the small team: the admin of the workspace and Davide, project manager of the Video
    project. Giulia and the others do not."""
    ProjectRole.objects.create(project=video.project, role="project_manager", member=video.davide)
    return video


def task_in(video, phase, name="Reel vendemmia in cantina", by=None):
    """A video made by the Account and taken to `phase` through the board, as a person would."""
    client = logged_in(by or video.davide)
    issue, _ = create(client, video, name=name)
    return move(client, video, issue, phase) if phase != "script" else issue


# The Board by phase -------------------------------------------------------------------------------------------------


@pytest.mark.unit
@pytest.mark.django_db
def test_the_board_gives_the_path_of_each_kind_of_work(team, day):
    """Checks 7 and 8: with one kind of work the columns can be the real phases, in the order of the path."""
    payload = logged_in(day["davide"]).get(f"{BASE}/sfera/").json()
    video = [column["key"] for column in payload["phases"]["video"]]
    # The phases of the Video template, in the order of the path, without Annullato; "Da pianificare" is not
    # there, since no video is in it.
    assert [key for key in video if key in VIDEO_PATH] == VIDEO_PATH
    assert "annullato" not in video and "da_pianificare" not in video
    names = {column["key"]: column["name"] for column in payload["phases"]["video"]}
    assert (names["girato"], names["montaggio"], names["pubblicazione"]) == (
        "Girato",
        "In montaggio",
        "Schedulato o pubblicato",
    )
    # Every task says its column: the phase of its template, the same in every project.
    by_title = {issue["name"]: issue for issue in payload["issues"]}
    assert by_title["Montaggio intervista chef"]["atlante_phase"] == "montaggio"
    assert by_title["Reel dietro le quinte"]["atlante_phase"] == "revisione_interna"
    assert by_title["Riprese palestra centro"]["atlante_phase"] == "da_girare"
    # The reels of the Social projects follow the phases of the posts: each has its column, at its place.
    assert by_title["Video backstage sfilata"]["atlante_phase"] == "grafica"
    assert {"struttura", "grafica"} <= set(video)
    assert video.index("struttura") < video.index("grafica")
    # Where a card left on a column goes: the state of that phase in the card's own project.
    for issue in payload["issues"]:
        assert payload["phase_states"][issue["project_id"]][issue["atlante_phase"]] == issue["state_id"]
    alfa = Project.objects.get(identifier="ALBV", workspace=team.ws)
    girato = PhaseBinding.objects.get(project=alfa, phase="girato")
    assert payload["phase_states"][str(alfa.id)]["girato"] == str(girato.state_id)
    assert "annullato" not in payload["phase_states"][str(alfa.id)]


@pytest.mark.unit
@pytest.mark.django_db
def test_a_phase_made_by_hand_has_its_column_where_it_is_in_its_project(team, day):
    """Check 14: a Video task of a project with one more phase made by hand: the phase has its own column, at the
    place of the path where it is in the project."""
    alfa = Project.objects.get(identifier="ALBV", workspace=team.ws)
    girato = PhaseBinding.objects.get(project=alfa, phase="girato").state
    montaggio = PhaseBinding.objects.get(project=alfa, phase="montaggio").state
    color = State.objects.create(
        project=alfa, workspace=team.ws, name="Color correction", group="started", color="#123456"
    )
    # Plane puts a new state last: the admins drag it between Girato and In montaggio.
    State.objects.filter(pk=color.pk).update(sequence=(girato.sequence + montaggio.sequence) / 2)
    issue = Issue.objects.get(name="Montaggio intervista chef", workspace=team.ws)
    Issue.objects.filter(pk=issue.pk).update(state=color)

    payload = logged_in(day["davide"]).get(f"{BASE}/sfera/").json()
    keys = [column["key"] for column in payload["phases"]["video"]]
    own = "stato:color correction"
    assert keys.index("girato") < keys.index(own) < keys.index("montaggio")
    column = next(column for column in payload["phases"]["video"] if column["key"] == own)
    assert (column["name"], column["group"], column["color"]) == ("Color correction", "started", "#123456")
    card = next(row for row in payload["issues"] if row["id"] == str(issue.id))
    assert card["atlante_phase"] == own
    # Only its own project has that phase: a card of another project cannot be left there.
    assert payload["phase_states"][str(alfa.id)][own] == str(color.id)
    delta = Project.objects.get(identifier="DLVV", workspace=team.ws)
    assert own not in payload["phase_states"][str(delta.id)]


@pytest.mark.unit
@pytest.mark.django_db
def test_da_pianificare_is_a_column_only_with_tasks(team, day):
    alfa = Project.objects.get(identifier="ALBV", workspace=team.ws)
    start = PhaseBinding.objects.get(project=alfa, phase="da_pianificare").state
    Issue.objects.filter(name="Montaggio intervista chef", workspace=team.ws).update(state=start)
    payload = logged_in(day["davide"]).get(f"{BASE}/sfera/").json()
    assert [column["key"] for column in payload["phases"]["video"]][0] == "da_pianificare"


# "Scegli editor e urgenza" ------------------------------------------------------------------------------------------


@pytest.mark.unit
@pytest.mark.django_db
def test_in_girato_without_editor_the_card_says_scegli_editor(team, coordinators):
    """In Girato, while the editor is not chosen, the card says "Scegli editor e urgenza": the board of the Sfera
    and the lists of the project carry the role still to choose."""
    video = coordinators
    issue = task_in(video, "girato")

    def chosen(client, url):
        payload = client.get(url).json()
        rows = payload.get("issues") or payload.get("results") or payload
        return next(row for row in rows if row["id"] == str(issue.id))["atlante_choose_role"]

    sfera = f"{BASE}/sfera/"
    project_list = f"{video.base}/issues/?per_page=100"
    assert chosen(logged_in(video.davide), sfera) == "editor"
    assert chosen(logged_in(video.davide), project_list) == "editor"
    # The lead videomaker chooses the editor: the label goes.
    TaskRole.objects.create(issue=issue, role="editor", member=video.virginia)
    assert chosen(logged_in(video.davide), sfera) is None
    assert chosen(logged_in(video.davide), project_list) is None
    # In the phases around it there is nothing to choose.
    TaskRole.objects.filter(issue=issue).delete()
    move(logged_in(video.davide), video, issue, "da_girare")
    assert chosen(logged_in(video.davide), sfera) is None


@pytest.mark.unit
@pytest.mark.django_db
def test_the_notice_scegli_editor_e_urgenza_goes_to_the_lead_videomaker_only(team, coordinators):
    """Check 6, the part of the 0.5: a video enters Girato and the notice "Scegli editor e urgenza" reaches the lead
    videomaker of the project, Daniele, and nobody else ("Avvisa anche" comes with the 0.6)."""
    video = coordinators
    issue = task_in(video, "da_girare")
    Notification.objects.all().delete()
    move(logged_in(video.davide), video, issue, "girato")

    notices = Notification.objects.filter(entity_identifier=issue.id)
    assert {notice.receiver_id for notice in notices} == {video.daniele.id}
    notice = notices.get()
    assert notice.data["issue_activity"]["field"] == "atlante_choose_role"
    assert notice.data["atlante"]["kind"] == "tocca_a_te"
    # In the page of the notices: its own sentence, among the "Tocca a te".
    page = notifications_payload(team.ws, video.daniele, today())
    row = next(row for row in page["rows"] if row["issue"]["id"] == str(issue.id))
    assert row["kind"] == "tocca_a_te" and page["counts"]["tutte"] == 1
    assert "".join(piece[0] for piece in row["text"]) == (
        "Scegli editor e urgenza: Reel vendemmia in cantina, fase Girato."
    )
    # Giulia, who is not the lead videomaker, has nothing.
    assert not Notification.objects.filter(receiver=video.giulia, entity_identifier=issue.id).exists()


@pytest.mark.unit
@pytest.mark.django_db
def test_the_notice_closes_as_soon_as_the_editor_is_chosen(team, coordinators):
    """Rick, 16 November (the choice 2 changes): "Scegli editor e urgenza" leaves the Notifiche and the count of "Tocca
    a te" as soon as somebody chooses the editor, whoever chooses it. The other notices of the task stay."""
    video = coordinators
    issue = task_in(video, "da_girare")
    Notification.objects.all().delete()
    move(logged_in(video.davide), video, issue, "girato")
    notice = Notification.objects.get(entity_identifier=issue.id, receiver=video.daniele)
    other = Notification.objects.create(
        workspace=team.ws,
        project=video.project,
        receiver=video.daniele,
        entity_identifier=issue.id,
        entity_name="issue",
        title="Un commento",
        data={**notice.data, "issue_activity": {**notice.data["issue_activity"], "field": "atlante_comment"}},
    )
    assert unread_counts(team.ws, video.daniele)["tutte"] == 1

    # Giulia, not the lead videomaker, chooses the editor in the sheet.
    choices = logged_in(video.giulia).patch(
        f"{video.atlante}/issues/{issue.id}/scelte/", {"editor": [str(video.virginia.id)]}, format="json"
    )
    assert choices.status_code == 200, choices.content
    notice.refresh_from_db()
    assert notice.archived_at is not None and notice.read_at is not None
    page = notifications_payload(team.ws, video.daniele, today())
    assert all(row["field"] != "atlante_choose_role" for row in page["rows"])
    assert unread_counts(team.ws, video.daniele)["tutte"] == 1  # the other notice of the task is still there
    other.refresh_from_db()
    assert other.archived_at is None
    # Changing the editor later does not touch anything else.
    logged_in(video.giulia).patch(
        f"{video.atlante}/issues/{issue.id}/scelte/", {"editor": [str(video.edoardo.id)]}, format="json"
    )
    other.refresh_from_db()
    assert other.archived_at is None


@pytest.mark.unit
@pytest.mark.django_db
def test_scegli_editor_e_urgenza_is_in_ti_chiedono_until_the_editor_is_chosen(team, coordinators):
    """Riprova del pezzo 9, giro 2, segnalazione 1: the notice takes the place of "Tocca a te", so it is in the panel
    "Ti chiedono" of the Home like the other "Tocca a te", and it leaves it when the editor is chosen."""
    video = coordinators
    issue = task_in(video, "da_girare")
    Notification.objects.all().delete()
    move(logged_in(video.davide), video, issue, "girato")

    panel = asks_panel(team.ws, video.daniele, today())
    row = next(row for row in panel["rows"] if row["issue_id"] == str(issue.id))
    assert row["kind"] == "tocca" and panel["count"] == 1
    assert "".join(piece[0] for piece in row["text"]) == (
        "Scegli editor e urgenza: Reel vendemmia in cantina, fase Girato."
    )
    chosen = logged_in(video.giulia).patch(
        f"{video.atlante}/issues/{issue.id}/scelte/", {"editor": [str(video.virginia.id)]}, format="json"
    )
    assert chosen.status_code == 200, chosen.content
    panel = asks_panel(team.ws, video.daniele, today())
    assert (panel["count"], panel["rows"]) == (0, [])


@pytest.mark.unit
@pytest.mark.django_db
def test_the_notice_of_another_task_and_a_refused_choice_keep_it_open(team, coordinators):
    """Security reviewer, giro 2: choosing the editor of a task closes only its own notice; a choice the server
    refuses (a guest, somebody out of the project, a person taken out of it) closes nothing."""
    video = coordinators
    first = task_in(video, "da_girare", name="Primo reel")
    second = task_in(video, "da_girare", name="Secondo reel")
    Notification.objects.all().delete()
    for issue in (first, second):
        move(logged_in(video.davide), video, issue, "girato")
    notice = {
        issue.id: Notification.objects.get(entity_identifier=issue.id, receiver=video.daniele) for issue in (first, second)
    }
    url = f"{video.atlante}/issues/{second.id}/scelte/"
    # Refused: a guest as editor; somebody of another workspace; a person taken out of the project.
    ProjectMember.objects.filter(project=video.project, member=video.edoardo).update(is_active=False)
    for editor in (team.ospite, team.estraneo, video.edoardo):
        refused = logged_in(video.giulia).patch(url, {"editor": [str(editor.id)]}, format="json")
        assert refused.status_code == 400, refused.content
    # Refused: who is not in the team of the project asks.
    for person in (team.ospite, team.estraneo):
        assert logged_in(person).patch(url, {"editor": [str(video.virginia.id)]}, format="json").status_code in (
            403,
            404,
        )
    assert not TaskRole.objects.filter(issue=second, role="editor").exists()
    notice[second.id].refresh_from_db()
    assert notice[second.id].archived_at is None
    # The editor of the first task: only its notice closes.
    chosen = logged_in(video.giulia).patch(
        f"{video.atlante}/issues/{first.id}/scelte/", {"editor": [str(video.virginia.id)]}, format="json"
    )
    assert chosen.status_code == 200, chosen.content
    for issue, closed in ((first, True), (second, False)):
        notice[issue.id].refresh_from_db()
        assert (notice[issue.id].archived_at is not None) is closed


@pytest.mark.unit
@pytest.mark.django_db
def test_the_field_editor_is_empty_until_somebody_chooses(team, coordinators):
    """Rick, 16 November: the Editor of a task is not the project's editor in its place; the interface reads
    `chosen_in_phase` and shows it empty. The Revisori keep the project's people."""
    video = coordinators
    issue = task_in(video, "girato")
    roles = {
        role["key"]: role
        for role in logged_in(video.davide).get(f"{video.atlante}/issues/{issue.id}/scelte/").json()["roles"]
    }
    editor = roles["editor"]
    assert editor["member_ids"] == [] and editor["chosen_in_phase"] is True
    assert editor["project_member_ids"] == [str(video.virginia.id)]  # the editors of the project, listed first
    assert roles["revisore_interno"]["chosen_in_phase"] is False


@pytest.mark.unit
@pytest.mark.django_db
def test_with_the_editor_already_chosen_the_notice_is_the_usual_one(team, coordinators):
    video = coordinators
    issue = task_in(video, "da_girare")
    TaskRole.objects.create(issue=issue, role="editor", member=video.virginia)
    Notification.objects.all().delete()
    move(logged_in(video.davide), video, issue, "girato")
    notice = Notification.objects.get(entity_identifier=issue.id, receiver=video.daniele)
    assert notice.data["issue_activity"]["field"] == "atlante_phase"


# The saved views: who sees, makes, changes and takes them away --------------------------------------------------------


def make_view(person, **more):
    response = logged_in(person).post(VIEWS, {**PRODUZIONE_VIDEO, **more}, format="json")
    assert response.status_code == 201, response.content
    return response.json()


@pytest.mark.contract
@pytest.mark.django_db
def test_who_sees_the_sfera_makes_and_lists_its_views(team, coordinators):
    """Check 1: "Salva come nuova vista" with the name "Produzione video": the view is in the menu of the views."""
    video = coordinators
    assert logged_in(video.davide).get(VIEWS).json() == {"views": []}
    made = make_view(video.davide)
    assert made["name"] == "Produzione video" and made["access"] == "sfera"
    assert made["mine"] is True and made["can_edit"] is True and made["owner_id"] == str(video.davide.id)
    # Check 13: what was saved comes back as it was saved; the rest is as the Sfera starts.
    assert made["settings"] == {**DEFAULTS, **PRODUZIONE_VIDEO["settings"]}
    # It is one of Plane's views of the workspace, with our row next to it.
    view = IssueView.objects.get(pk=made["id"])
    assert view.project_id is None and view.workspace_id == team.ws.id and view.owned_by_id == video.davide.id
    assert SferaView.objects.filter(view=view).count() == 1
    # The admin, who sees the Sfera, finds it too: not theirs, but they can change it.
    listed = logged_in(team.admin).get(VIEWS).json()["views"]
    assert [(row["name"], row["mine"], row["can_edit"]) for row in listed] == [("Produzione video", False, True)]


@pytest.mark.contract
@pytest.mark.django_db
def test_who_does_not_see_the_sfera_has_no_views_not_even_with_the_link(team, coordinators):
    """Security: Virginia and Giulia do not see the Sfera, the guest neither: no list, no view by its address, no
    change, nothing from Plane's own addresses of the views either."""
    video = coordinators
    made = make_view(video.davide)
    one = f"{VIEWS}{made['id']}/"
    for person in (video.virginia, video.giulia, team.membro, team.ospite, team.estraneo):
        client = logged_in(person)
        assert client.get(VIEWS).status_code == 403
        assert client.post(VIEWS, PRODUZIONE_VIDEO, format="json").status_code == 403
        assert client.patch(one, {"name": "Mia"}, format="json").status_code == 403
        assert client.delete(one).status_code == 403
        assert client.get(f"{BASE}/sfera/progetti/?tipo=video").status_code == 403
        assert client.get(f"{BASE}/sfera/").status_code == 403
    assert IssueView.objects.get(pk=made["id"]).name == "Produzione video"
    assert IssueView.objects.count() == 1


@pytest.mark.contract
@pytest.mark.django_db
def test_a_view_of_the_sfera_is_nobody_s_favorite(team, coordinators):
    """Security reviewer, 16 November: Plane lets every member keep a view of the workspace among the favorites, and
    the list of the favorites says its name. A view of the Sfera is refused, for who does not see the Sfera and for
    who does: it is opened from the Sfera only."""
    video = coordinators
    made = make_view(video.davide)
    favorites = "/api/workspaces/spazio-prova/user-favorites/"
    body = {"entity_type": "view", "entity_identifier": made["id"]}
    for person in (video.virginia, video.giulia, team.ospite, video.davide, team.admin):
        client = logged_in(person)
        assert client.post(favorites, body, format="json").status_code in (400, 403, 404)
        listed = client.get(favorites)
        assert "Produzione video" not in json.dumps(listed.json() if listed.status_code == 200 else [])
    assert not UserFavorite.objects.filter(entity_identifier=made["id"]).exists()
    # One made before this rule shows nothing any more.
    UserFavorite.objects.create(
        workspace=team.ws, user=video.virginia, entity_type="view", entity_identifier=made["id"]
    )
    listed = logged_in(video.virginia).get(favorites)
    assert listed.status_code == 200 and "Produzione video" not in json.dumps(listed.json(), default=str)
    # Plane's own views of the workspace can still be favorites.
    plane = logged_in(video.virginia).post(PLANE_VIEWS, {"name": "Le mie task"}, format="json").json()
    kept = logged_in(video.virginia).post(
        favorites, {"entity_type": "view", "entity_identifier": plane["id"]}, format="json"
    )
    assert kept.status_code in (200, 201), kept.content


@pytest.mark.contract
@pytest.mark.django_db
def test_the_views_of_another_workspace_do_not_exist(team, coordinators):
    """Security reviewer, 16 November: the admin of another workspace, with their own address and the id of a view of
    this one, finds nothing: neither from the Sfera nor from Plane's addresses of the views."""
    video = coordinators
    made = make_view(video.davide)
    stranger = logged_in(team.estraneo)
    theirs = f"/api/atlante/workspaces/altro-spazio/sfera/viste/{made['id']}/"
    assert stranger.get("/api/atlante/workspaces/altro-spazio/sfera/viste/").json() == {"views": []}
    assert stranger.patch(theirs, {"name": "Presa"}, format="json").status_code == 404
    assert stranger.delete(theirs).status_code == 404
    plane = f"/api/workspaces/altro-spazio/views/{made['id']}/"
    assert stranger.get(plane).status_code == 404
    assert stranger.patch(plane, {"name": "Presa"}, format="json").status_code in (403, 404)
    assert stranger.delete(plane).status_code in (403, 404)
    view = IssueView.objects.get(pk=made["id"])
    assert view.name == "Produzione video" and view.workspace_id == team.ws.id


@pytest.mark.contract
@pytest.mark.django_db
def test_a_person_makes_a_limited_number_of_views(team, coordinators, monkeypatch):
    """Security reviewer, 16 November: the list of the views is sent whole at every visit of the Sfera."""
    from plane.atlante import sfera_views

    monkeypatch.setattr(sfera_views, "VIEWS_MAX", 2)
    monkeypatch.setattr(sfera_views, "TOO_MANY", {"error": "Hai già 2 viste: eliminane una prima di crearne un'altra."})
    video = coordinators
    first = make_view(video.davide, name="Prima")
    make_view(video.davide, name="Seconda")
    refused = logged_in(video.davide).post(VIEWS, {**PRODUZIONE_VIDEO, "name": "Terza"}, format="json")
    assert refused.status_code == 400 and "eliminane una" in refused.json()["error"]
    # The limit is of each person, and a view taken away makes room.
    make_view(team.admin, name="Dell'amministratore")
    assert logged_in(video.davide).delete(f"{VIEWS}{first['id']}/").status_code == 204
    make_view(video.davide, name="Terza")


@pytest.mark.contract
@pytest.mark.django_db
def test_plane_never_shows_a_view_of_the_sfera(team, coordinators):
    """Plane's views of the workspace (Visualizzazioni) are for every member: a view of the Sfera is not among them,
    for nobody, and Plane's addresses neither open, change nor take it away."""
    video = coordinators
    made = make_view(video.davide)
    plane = logged_in(video.virginia).post(PLANE_VIEWS, {"name": "Le mie task"}, format="json")
    assert plane.status_code == 201, plane.content
    for person in (video.virginia, video.davide, team.admin, team.ospite):
        client = logged_in(person)
        listed = client.get(PLANE_VIEWS)
        assert listed.status_code == 200
        assert "Produzione video" not in {row["name"] for row in listed.json()}
        assert client.get(f"{PLANE_VIEWS}{made['id']}/").status_code == 404
        assert client.patch(f"{PLANE_VIEWS}{made['id']}/", {"name": "Presa"}, format="json").status_code == 404
        # Plane itself refuses the whole replacement of a view, for every view.
        assert client.put(f"{PLANE_VIEWS}{made['id']}/", {"name": "Presa"}, format="json").status_code in (404, 405)
        assert client.delete(f"{PLANE_VIEWS}{made['id']}/").status_code == 404
    assert IssueView.objects.get(pk=made["id"]).name == "Produzione video"
    # Plane's own views stay Plane's: Virginia finds, changes and takes away hers; the Sfera does not list it.
    virginia = logged_in(video.virginia)
    assert "Le mie task" in {row["name"] for row in virginia.get(PLANE_VIEWS).json()}
    own = f"{PLANE_VIEWS}{plane.json()['id']}/"
    assert virginia.patch(own, {"name": "Le mie"}, format="json").status_code == 200
    assert [row["name"] for row in logged_in(video.davide).get(VIEWS).json()["views"]] == ["Produzione video"]
    assert virginia.delete(own).status_code == 204


@pytest.mark.contract
@pytest.mark.django_db
def test_solo_io_is_seen_only_by_who_made_it(team, coordinators):
    video = coordinators
    private = make_view(video.davide, name="Le mie prove", access="io")
    assert private["access"] == "io"
    one = f"{VIEWS}{private['id']}/"
    # The admin does not find it, and by its address it does not exist for them.
    assert logged_in(team.admin).get(VIEWS).json() == {"views": []}
    assert logged_in(team.admin).patch(one, {"name": "Presa"}, format="json").status_code == 404
    assert logged_in(team.admin).delete(one).status_code == 404
    assert [row["name"] for row in logged_in(video.davide).get(VIEWS).json()["views"]] == ["Le mie prove"]
    # Who made it shows it to who sees the Sfera, and takes it back.
    assert logged_in(video.davide).patch(one, {"access": "sfera"}, format="json").json()["access"] == "sfera"
    assert [row["name"] for row in logged_in(team.admin).get(VIEWS).json()["views"]] == ["Le mie prove"]
    assert logged_in(video.davide).patch(one, {"access": "io"}, format="json").status_code == 200
    assert logged_in(team.admin).get(VIEWS).json() == {"views": []}


@pytest.mark.contract
@pytest.mark.django_db
def test_a_view_is_changed_and_taken_away_by_who_made_it_and_by_the_admin(team, coordinators):
    video = coordinators
    # A second project manager, who sees the Sfera but made nothing.
    ProjectRole.objects.create(project=video.project, role="project_manager", member=video.giulia)
    made = make_view(video.davide)
    one = f"{VIEWS}{made['id']}/"
    changed = {"settings": {**PRODUZIONE_VIDEO["settings"], "delivery": "ritardo"}}

    # Giulia sees it and opens it, but it is not hers.
    assert [row["can_edit"] for row in logged_in(video.giulia).get(VIEWS).json()["views"]] == [False]
    assert logged_in(video.giulia).patch(one, changed, format="json").status_code == 403
    assert logged_in(video.giulia).delete(one).status_code == 403
    assert SferaView.objects.get(view_id=made["id"]).settings["delivery"] == "tutte"

    # Who made it saves the change ("Salva" of the bar "Hai cambiato Produzione video").
    saved = logged_in(video.davide).patch(one, changed, format="json")
    assert saved.status_code == 200 and saved.json()["settings"]["delivery"] == "ritardo"
    assert saved.json()["settings"]["closedPhases"] == PRODUZIONE_VIDEO["settings"]["closedPhases"]
    # The admin too ("Modifica"), but who sees the view stays the choice of who made it.
    renamed = logged_in(team.admin).patch(one, {"name": "Video in produzione"}, format="json")
    assert renamed.status_code == 200 and renamed.json()["name"] == "Video in produzione"
    hidden = logged_in(team.admin).patch(one, {"access": "io"}, format="json")
    assert hidden.status_code == 400 and IssueView.objects.get(pk=made["id"]).access == 1
    # "Elimina": the admin can. The row stays, marked as taken away, as Plane does with its views.
    assert logged_in(team.admin).delete(one).status_code == 204
    assert logged_in(video.davide).get(VIEWS).json() == {"views": []}
    assert IssueView.all_objects.get(pk=made["id"]).deleted_at is not None
    assert logged_in(video.davide).patch(one, {"name": "Torna"}, format="json").status_code == 404


@pytest.mark.contract
@pytest.mark.django_db
def test_what_a_view_cannot_be(team, coordinators):
    """The fields are read one by one: what is not a choice of the Sfera is refused or not read."""
    video = coordinators
    client = logged_in(video.davide)
    made = make_view(video.davide)

    def refused(**body):
        response = client.post(VIEWS, {**PRODUZIONE_VIDEO, "name": "Un'altra", **body}, format="json")
        assert response.status_code == 400, response.content
        return response.json()["error"]

    assert refused(name="  ") == "Dai un nome alla vista."
    assert refused(name="produzione VIDEO") == "C'è già una vista con questo nome."
    # "Tutto il lavoro" is the Sfera itself: no view takes its name.
    assert refused(name="Tutto il lavoro") == "C'è già una vista con questo nome."
    assert "troppo lungo" in refused(name="x" * 81)
    assert refused(access="tutti") == "Chi la vede: valore non valido."
    # The choice by name comes with the 0.6: not yet a value.
    assert refused(access="persone") == "Chi la vede: valore non valido."
    for wrong in (
        {"layout": "gantt"},
        {"columns": "stati"},
        {"rows": "fase"},
        {"delivery": "ieri"},
        {"workType": "cinema"},
        {"executor": "non-una-persona"},
        {"executor": str(team.estraneo.id)},
        {"clients": ["non-un-cliente"]},
        {"clients": "tutti"},
        {"closedPhases": [{"key": "fatto"}]},
        {"closedPhases": ["x" * 121]},
        {"onlyFollowed": "sì"},
    ):
        refused(settings={**PRODUZIONE_VIDEO["settings"], **wrong})
    refused(filters="priority=urgent")
    refused(filters={"and": [{"name__icontains": "x" * 25_000}]})
    assert IssueView.objects.count() == 1

    # Fields in more are not read: the view stays of who made it, in this workspace, of no project.
    response = client.post(
        VIEWS,
        {
            **PRODUZIONE_VIDEO,
            "name": "Con campi in più",
            "owned_by": str(team.admin.id),
            "workspace": str(team.other.id),
            "project": str(video.project.id),
            "is_locked": True,
            "query": {"project__in": [str(video.project.id)]},
            "settings": {**PRODUZIONE_VIDEO["settings"], "people": [str(video.giulia.id)], "inMenu": True},
        },
        format="json",
    )
    assert response.status_code == 201, response.content
    view = IssueView.objects.get(pk=response.json()["id"])
    assert (view.owned_by_id, view.workspace_id, view.project_id) == (video.davide.id, team.ws.id, None)
    assert view.is_locked is False and view.query == {}
    assert set(response.json()["settings"]) == set(DEFAULTS)
    # The columns by phase are of one kind of work: without it, the moments.
    plain = client.post(
        VIEWS,
        {"name": "Tutto per persona", "access": "io", "settings": {"columns": "fasi", "rows": "persona"}},
        format="json",
    )
    assert plain.status_code == 201 and plain.json()["settings"]["columns"] == "momenti"
    # Changing a view: the same checks, and the name of another view is taken.
    one = f"{VIEWS}{made['id']}/"
    assert client.patch(one, {"name": "Con campi in più"}, format="json").status_code == 400
    assert client.patch(one, {"name": "Produzione video"}, format="json").status_code == 200
    assert client.patch(one, {"settings": {"layout": "gantt"}}, format="json").status_code == 400
    assert client.patch(one, {"owned_by": str(team.admin.id)}, format="json").status_code == 200
    assert IssueView.objects.get(pk=made["id"]).owned_by_id == video.davide.id


# A view shows only what the person can already see --------------------------------------------------------------------


@pytest.mark.contract
@pytest.mark.django_db
def test_a_view_made_by_somebody_else_shows_only_the_tasks_the_person_can_see(team, coordinators):
    """Security: the admin makes a view over every Video; Davide, project manager of one project and not in the other,
    opens it and gets only the tasks, the phases and the projects of his."""
    video = coordinators
    mine = task_in(video, "girato", name="Video che Davide vede")
    # A second Video project, where Davide is not: the admin and Giulia are.
    other, _ = make_project(team.ws, "GMPV", [(team.admin, ADMIN), (video.giulia, MEMBER)])
    apply_template(other, "video")
    ProjectRole.objects.create(project=other, role="account", member=video.giulia)
    hidden_state = PhaseBinding.objects.get(project=other, phase="girato").state
    with impersonate(video.giulia):
        hidden = Issue.objects.create(
            project=other, workspace=team.ws, name="Video che Davide non vede", state=hidden_state
        )
    TaskType.objects.get_or_create(issue=hidden, defaults={"kind": "video"})

    filters = {"and": [{"state_group__in": "started"}]}
    view = make_view(team.admin, name="Tutti i video", filters=filters)
    asked = f"{BASE}/sfera/?filters={json.dumps(view['filters'])}"

    everything = logged_in(team.admin).get(asked).json()
    videos = {row["name"] for row in everything["issues"] if row["atlante_work_type"] == "video"}
    assert videos == {"Video che Davide vede", "Video che Davide non vede"}
    assert set(everything["phase_states"]) == {str(video.project.id), str(other.id)}

    davide = logged_in(video.davide)
    assert [row["name"] for row in davide.get(VIEWS).json()["views"]] == ["Tutti i video"]
    seen = davide.get(asked).json()
    assert [row["id"] for row in seen["issues"] if row["atlante_work_type"] == "video"] == [str(mine.id)]
    assert {row["project_id"] for row in seen["issues"]} == {str(video.project.id)}
    assert set(seen["phase_states"]) == {str(video.project.id)}
    assert str(hidden.id) not in json.dumps(seen) and str(other.id) not in json.dumps(seen)
    # And a task made from the view goes only where he can make tasks.
    allowed = davide.get(f"{BASE}/sfera/progetti/?tipo=video").json()
    assert allowed["project_ids"] == [str(video.project.id)] and set(allowed["phase_states"]) == {str(video.project.id)}


# A new task from a view -----------------------------------------------------------------------------------------------


@pytest.mark.contract
@pytest.mark.django_db
def test_the_projects_a_task_made_from_a_view_can_go_to(team, coordinators):
    """Checks 4 and 5: from "Produzione video" only the Video projects where the person can make tasks; from a view
    with Brand, only the Brand ones; with one client, its projects."""
    video = coordinators
    admin = logged_in(team.admin)
    brand, _ = make_project(team.ws, "GMPB", [(team.admin, ADMIN), (video.davide, GUEST)])
    apply_template(brand, "brand")
    ProjectRole.objects.create(project=brand, role="project_manager", member=video.davide)
    plain, _ = make_project(team.ws, "INTR", [(team.admin, MEMBER)])
    archived, _ = make_project(team.ws, "VECC", [(team.admin, ADMIN)])
    apply_template(archived, "video")
    Project.objects.filter(pk=archived.pk).update(archived_at="2026-01-01T00:00:00Z")

    def projects(person, query=""):
        response = logged_in(person).get(f"{BASE}/sfera/progetti/{query}")
        assert response.status_code == 200, response.content
        return set(response.json()["project_ids"])

    assert projects(team.admin, "?tipo=video") == {str(video.project.id)}
    assert projects(team.admin, "?tipo=brand") == {str(brand.id)}
    # Without a kind of work: every project where the person makes tasks, not the archived ones.
    assert projects(team.admin) == {str(video.project.id), str(brand.id), str(plain.id)}
    # Davide is a guest of the Brand project: he cannot make tasks there.
    assert projects(video.davide, "?tipo=brand") == set()
    assert projects(video.davide) == {str(video.project.id)}
    assert admin.get(f"{BASE}/sfera/progetti/?tipo=cinema").status_code == 400
    assert admin.get(f"{BASE}/sfera/progetti/?cliente=non-un-cliente").status_code == 400
    # A kind of work without a template of its own: the projects that already have tasks of that kind.
    assert projects(team.admin, "?tipo=copertina") == set()
    cover = Issue.objects.create(project=video.project, workspace=team.ws, name="Copertina", state=video.states["script"])
    TaskType.objects.update_or_create(issue=cover, defaults={"kind": "copertina"})
    assert projects(team.admin, "?tipo=copertina") == {str(video.project.id)}

    # With one client in the view: its projects, and the ones without a client (the task takes the client itself).
    from plane.atlante.models import Client, ProjectClient

    alfa = Client.objects.create(workspace=team.ws, name="Alfa Biscotti", code="ALFB")
    gamma = Client.objects.create(workspace=team.ws, name="Gamma Palestre", code="GMPL")
    ProjectClient.objects.create(project=video.project, client=alfa, workspace=team.ws)
    ProjectClient.objects.create(project=brand, client=gamma, workspace=team.ws)
    assert projects(team.admin, f"?cliente={alfa.id}") == {str(video.project.id), str(plain.id)}
    assert projects(team.admin, f"?tipo=brand&cliente={alfa.id}") == set()
    assert ProjectTemplate.objects.get(project=brand).template == "brand"


@pytest.mark.unit
@pytest.mark.django_db
def test_a_task_made_from_the_plus_of_a_column_is_born_in_that_phase(team, coordinators):
    """Check 4: with the + on top of Girato the task is born in Girato, as in the board of the project, with the
    kind of work of the project (Video) and the rules of the phase (the lead videomaker has it)."""
    video = coordinators
    # The project has no task on the board yet: the window still knows where Girato is in it.
    assert logged_in(video.davide).get(f"{BASE}/sfera/").json()["phase_states"] == {}
    targets = logged_in(video.davide).get(f"{BASE}/sfera/progetti/?tipo=video").json()["phase_states"]
    girato = targets[str(video.project.id)]["girato"]
    assert "annullato" not in targets[str(video.project.id)]
    made, _ = create(logged_in(video.davide), video, name="Spot iscrizioni di gennaio", state_id=girato)
    assert made.state_id == video.states["girato"].id
    assert TaskType.objects.get(issue=made).kind == "video"
    assert ProjectMember.objects.filter(project=video.project, member=video.daniele).exists()
    rows = logged_in(video.davide).get(f"{BASE}/sfera/").json()["issues"]
    card = next(row for row in rows if row["id"] == str(made.id))
    assert (card["atlante_phase"], card["atlante_choose_role"]) == ("girato", "editor")
    assert card["assignee_ids"] == [str(video.daniele.id)]


# The view of the test data --------------------------------------------------------------------------------------------


@pytest.mark.unit
@pytest.mark.django_db
def test_the_view_produzione_video_of_the_test_data(team, day):
    """Checks 8 and 13: "Produzione video" opens with Tipo di lavoro Video, Colonne Fasi, Righe per Persona and the
    columns Da girare, Girato, In montaggio, Copertina in grafica and Revisione interna; the other phases are closed
    in the bar. Made once, for who sees the Sfera."""
    from plane.atlante.sfera_views import PRODUZIONE_VIDEO_OPEN, make_produzione_video

    view, made = make_produzione_video(team.ws, day["rick"])
    assert made and view.access == 1 and view.owned_by_id == day["rick"].id
    assert make_produzione_video(team.ws, day["rick"]) == (view, False)
    listed = logged_in(day["davide"]).get(VIEWS).json()["views"]
    assert [row["name"] for row in listed] == ["Produzione video"]
    settings = listed[0]["settings"]
    assert (settings["layout"], settings["columns"], settings["rows"], settings["workType"]) == (
        "bacheca",
        "fasi",
        "persona",
        "video",
    )
    path = [column["key"] for column in logged_in(day["davide"]).get(f"{BASE}/sfera/").json()["phases"]["video"]]
    assert [key for key in path if key not in settings["closedPhases"]] == list(PRODUZIONE_VIDEO_OPEN)
    assert {"script", "approvazione_script", "approvazione_cliente", "pubblicazione", "fatto"} <= set(
        settings["closedPhases"]
    )
    # Virginia does not see the Sfera: no view for her.
    assert logged_in(day["virginia"]).get(VIEWS).status_code == 403


@pytest.mark.unit
@pytest.mark.django_db
def test_the_tasks_made_before_the_kinds_of_work_get_the_kind_of_their_template(team, coordinators):
    from plane.atlante.sfera_views import give_missing_work_types

    video = coordinators
    old = Issue.objects.create(project=video.project, workspace=team.ws, name="Nata prima", state=video.states["script"])
    typed = Issue.objects.create(project=video.project, workspace=team.ws, name="Con il tipo", state=video.states["script"])
    TaskType.objects.filter(issue=old).delete()
    TaskType.objects.update_or_create(issue=typed, defaults={"kind": "copertina"})
    plain, _ = make_project(team.ws, "INTR", [(team.admin, ADMIN)])
    outside = Issue.objects.create(project=plain, workspace=team.ws, name="Senza modello", state=_["started"])
    assert give_missing_work_types(team.ws) == 1
    assert TaskType.objects.get(issue=old).kind == "video"
    # What already has a kind keeps it; a task of a project without a template has none.
    assert TaskType.objects.get(issue=typed).kind == "copertina"
    assert not TaskType.objects.filter(issue=outside).exists()
    assert give_missing_work_types(team.ws) == 0
