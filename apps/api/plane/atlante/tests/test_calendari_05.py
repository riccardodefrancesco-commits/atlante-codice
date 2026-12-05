# Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""The calendars (compito 03, pezzo 3; gen10.py and gen11.py of zeta3-progetti): Il tuo lavoro, view Calendar, and
the calendar of the project, on the example day of the designs: Tuesday 27 October 2026."""

import json
from datetime import date, timedelta

import pytest

from plane.atlante import example_day, phases
from plane.atlante.calendar import finished_parts, project_calendar, your_work_calendar
from plane.atlante.models import TaskDate
from plane.atlante.my_work import done_rows
from plane.atlante.phases import as_on
from plane.atlante.tests.conftest import create, executors, logged_in, move
from plane.db.models import Issue, Project, State

TUESDAY = date(2026, 10, 27)
MONTH = (date(2026, 9, 28), date(2026, 10, 30))


@pytest.fixture
def day(team):
    people = example_day.build(team.ws, TUESDAY)
    with as_on(TUESDAY):
        yield people


def calendar(team, person, which="consegna", viewer=None, days=MONTH):
    return your_work_calendar(team.ws, viewer or person, person, *days, which, TUESDAY)


def by_day(payload):
    result = {}
    for entry in payload["entries"]:
        result.setdefault(entry["day"], []).append((entry["title"], entry["state"]))
    return result


@pytest.mark.unit
@pytest.mark.django_db
def test_virginia_her_month_with_delivery(team, day):
    days = by_day(calendar(team, day["virginia"]))

    assert days["2026-10-26"] == [("Montaggio intervista chef", "rit")]
    # Today: her two deliveries, then the one she finished at 10:05 (in "Fatte oggi" until tomorrow, even if in
    # Revisione interna she still corrects it), at the bottom.
    assert days["2026-10-27"][:2] == [("Montaggio reel listino", ""), ("Montaggio stories evento", "")]
    assert ("Montaggio reel ricetta d'autunno", "fatta") == days["2026-10-27"][-1]
    assert days["2026-10-28"][0] == ("Reel tutorial ricetta", "")
    # The done ones of the weeks before, on the day she finished her part.
    assert ("Montaggio intervista enologo", "fatta") in days["2026-10-23"]
    assert ("Reel offerta di Natale", "fatta") in days["2026-10-22"]
    assert ("Montaggio reel vendemmia 2025", "fatta") in days["2026-10-15"]
    # Each task once.
    titles = [title for entries in days.values() for title, _ in entries]
    assert len(titles) == len(set(titles))


@pytest.mark.unit
@pytest.mark.django_db
def test_on_the_way_says_who_works_before(team, day):
    payload = calendar(team, day["virginia"])
    coming = {entry["title"]: entry for entry in payload["entries"] if entry["state"] == "arrivo"}

    # A script of a Video project: Virginia edits after it. (The carousels of a Social project go to the graphic
    # designer: prova del pezzo 6.)
    spot = coming["Script spot di Natale"]
    assert spot["day"] == "2026-10-28"
    assert spot["before"]["after"] == "Arriva a te dopo lo script"
    assert spot["before"]["people"] == ["Giulia"]
    assert spot["before"]["phase"] == "Script"
    assert spot["before"]["dates"] == "Consegna mer 28"
    assert "Caroselli ricette" not in coming
    # On the way after her own: inside the day they come after the ones to do.
    states = [state for _, state in by_day(payload)["2026-10-27"]]
    assert states == sorted(states, key=["rit", "", "arrivo", "fatta"].index)


@pytest.mark.unit
@pytest.mark.django_db
def test_with_publication_only_the_tasks_with_that_date(team, day):
    next_weeks = (date(2026, 10, 26), date(2026, 11, 13))
    payload = calendar(team, day["virginia"], "pubblicazione", days=next_weeks)
    places = {entry["title"]: entry["day"] for entry in payload["entries"]}

    assert places == {
        "Reel tutorial ricetta": example_day.on(TUESDAY, 9).isoformat(),
        "Reel dietro le quinte": example_day.on(TUESDAY, 11).isoformat(),
        "Video backstage sfilata": example_day.on(TUESDAY, 8).isoformat(),
    }
    assert payload["which"] == "pubblicazione"


@pytest.mark.unit
@pytest.mark.django_db
def test_someone_else_sees_it_without_moving_anything(team, day):
    own = calendar(team, day["virginia"])
    seen_by_davide = calendar(team, day["virginia"], viewer=day["davide"])

    assert own["editable"] is True
    assert seen_by_davide["editable"] is False
    assert by_day(seen_by_davide)["2026-10-26"] == [("Montaggio intervista chef", "rit")]


@pytest.mark.unit
@pytest.mark.django_db
def test_project_calendar_green_closed_red_late(team, day):
    project = Project.objects.get(workspace=team.ws, identifier="ALBV")
    closed = State.objects.get(project=project, name="Fatto")
    issue = Issue.objects.create(project=project, workspace=team.ws, name="Reel menu d'autunno", state=closed)
    TaskDate.objects.create(issue=issue, kind="pubblicazione", day=date(2026, 10, 7))
    late = Issue.objects.get(name="Reel tutorial ricetta")
    TaskDate.objects.filter(issue=late, kind="pubblicazione").update(day=date(2026, 10, 23))

    payload = project_calendar(team.ws, day["davide"], project.id, *MONTH, "pubblicazione", TUESDAY)
    days = by_day(payload)

    assert days["2026-10-07"] == [("Reel menu d'autunno", "fatta")]
    assert days["2026-10-23"] == [("Reel tutorial ricetta", "rit")]
    assert all(entry["project_id"] == str(project.id) for entry in payload["entries"])
    delivered = by_day(project_calendar(team.ws, day["davide"], project.id, *MONTH, "consegna", TUESDAY))
    assert ("Montaggio intervista chef", "rit") in delivered["2026-10-26"]


@pytest.mark.unit
@pytest.mark.django_db
def test_the_addresses_check_the_request(team, day):
    client = logged_in(day["virginia"])
    base = "/api/atlante/workspaces/spazio-prova"
    person = day["virginia"].id

    ok = client.get(f"{base}/il-tuo-lavoro/{person}/calendario/?da=2026-09-28&a=2026-10-30&date=consegna")
    assert ok.status_code == 200 and ok.json()["entries"]
    assert client.get(f"{base}/il-tuo-lavoro/{person}/calendario/?da=2026-09-28&a=2027-01-30").status_code == 400
    assert client.get(f"{base}/il-tuo-lavoro/{person}/calendario/?da=2026-10-30&a=2026-09-28").status_code == 400
    wrong = client.get(f"{base}/il-tuo-lavoro/{person}/calendario/?da=2026-09-28&a=2026-10-30&date=riprese")
    assert wrong.status_code == 400
    project = Project.objects.get(workspace=team.ws, identifier="ALBV")
    seen = client.get(f"{base}/projects/{project.id}/calendario/?da=2026-09-28&a=2026-10-30&date=pubblicazione")
    assert seen.status_code == 200
    stranger = logged_in(team.estraneo)
    blocked = stranger.get(f"{base}/projects/{project.id}/calendario/?da=2026-09-28&a=2026-10-30")
    assert blocked.status_code == 403


@pytest.mark.unit
@pytest.mark.django_db
def test_the_month_of_elena_in_her_calendar_and_in_the_project(team, day):
    assert example_day.month_of_elena(team.ws, TUESDAY) == len(example_day.MONTH_OF_ELENA)

    days = by_day(calendar(team, day["elena"]))
    finished = example_day.add_working_days(TUESDAY, -5).isoformat()
    assert ("Grafiche Black Friday", "fatta") in days[finished]
    assert ("Post orari negozio", "fatta") in days[finished]
    project = Project.objects.get(workspace=team.ws, identifier="ALBV")
    published = by_day(project_calendar(team.ws, day["davide"], project.id, *MONTH, "pubblicazione", TUESDAY))
    on_the_day = example_day.add_working_days(example_day.add_working_days(TUESDAY, -15), 2).isoformat()
    assert ("Copertina reel ricetta", "fatta") in published[on_the_day]


@pytest.mark.unit
@pytest.mark.django_db
def test_plane_filters_also_in_the_calendar_and_in_the_list(team, day):
    client = logged_in(day["virginia"])
    base = "/api/atlante/workspaces/spazio-prova"
    person = day["virginia"].id
    urgent = json.dumps({"priority__in": "urgent"})

    calendar_rows = client.get(
        f"{base}/il-tuo-lavoro/{person}/calendario/?da=2026-09-28&a=2026-10-30&filters={urgent}"
    ).json()["entries"]
    # Her urgent one. ("Piano editoriale di novembre" is of a Social project: it does not come to the editor, prova
    # del pezzo 6.)
    assert {entry["title"] for entry in calendar_rows} == {"Reel tutorial ricetta"}
    list_rows = client.get(f"{base}/il-tuo-lavoro/{person}/?filters={urgent}").json()["rows"]
    assert {row["title"] for row in list_rows} <= {"Reel tutorial ricetta"}
    project = Project.objects.get(workspace=team.ws, identifier="ALBV")
    project_rows = client.get(
        f"{base}/projects/{project.id}/calendario/?da=2026-09-28&a=2026-10-30&date=consegna&filters={urgent}"
    ).json()["entries"]
    assert {entry["priority"] for entry in project_rows} == {"urgent"}


def of_task(payload, issue):
    return [(entry["day"], entry["state"]) for entry in payload["entries"] if entry["id"] == str(issue.id)]


@pytest.mark.unit
@pytest.mark.django_db
def test_a_task_back_in_the_phase_of_the_person_is_to_do_again(team, video):
    """Riprova breve dell'11 novembre, segnalazione 2: DLVV-16 of Giulia went from Script to Approvazione script,
    then Annullato, then Script again. The Calendar kept it on the day she "finished", with the green tick, and not
    on its delivery; the Elenco was right. The same rule for the two: a task that came back to the person is to do
    again. Dates computed from the day the test runs: no fixed day meets the real clock."""
    member, giulia = logged_in(team.membro), video.giulia
    issue, _ = create(member, video, name="Script che torna")
    assert executors(issue) == {giulia.id}
    issue = move(member, video, issue, "approvazione_script")
    day = phases.today()
    days = (day - timedelta(days=45), day + timedelta(days=45))

    def calendar_of(person):
        return of_task(your_work_calendar(team.ws, person, person, *days, "consegna", day), issue)

    # Her part is done: on the day she finished it, green.
    assert calendar_of(giulia) == [(day.isoformat(), "fatta")]
    assert issue.id in finished_parts(team.ws, giulia)

    issue = move(member, video, issue, "annullato")
    issue = move(member, video, issue, "script")
    assert executors(issue) == {giulia.id}
    # A delivery by hand, so that the task has its day in the calendar whatever the rule of the phase gives.
    due = day + timedelta(days=10)
    response = member.patch(f"{video.base}/issues/{issue.id}/", {"target_date": due.isoformat()}, format="json")
    assert response.status_code == 204, response.content
    issue.refresh_from_db()
    assert issue.target_date == due
    # Back to her: open, on its delivery, once; not among the done ones, as in the Elenco.
    assert calendar_of(giulia) == [(issue.target_date.isoformat(), "")]
    assert issue.id not in finished_parts(team.ws, giulia)
    assert str(issue.id) not in {row["id"] for row in done_rows(team.ws, giulia, day, day.replace(day=1))}


@pytest.mark.unit
@pytest.mark.django_db
def test_the_corrections_bring_the_edit_back_to_do(team, video):
    """The same with the corrections of the client: In montaggio, Revisione interna, Approvazione cliente, and the
    reel comes back to In montaggio. For the editor it is to do again, in the Calendar and on the Board of Il tuo
    lavoro, not finished."""
    member, virginia = logged_in(team.membro), video.virginia
    issue, _ = create(member, video, name="Reel che torna in montaggio")
    issue = move(member, video, issue, "montaggio")
    assert executors(issue) == {virginia.id}
    issue = move(member, video, issue, "revisione_interna")
    assert issue.id in finished_parts(team.ws, virginia)
    # Someone else brings it back (the same person at once would be an "Annulla", which already takes the part away).
    issue = move(logged_in(team.admin), video, issue, "montaggio")
    assert executors(issue) == {virginia.id}
    assert issue.id not in finished_parts(team.ws, virginia)
    day = phases.today()
    payload = your_work_calendar(
        team.ws, virginia, virginia, day - timedelta(days=45), day + timedelta(days=45), "consegna", day
    )
    assert [state for _, state in of_task(payload, issue)] in ([""], ["rit"])
    board = logged_in(virginia).get(f"{team.base}/il-tuo-lavoro/{virginia.id}/bacheca/")
    assert board.status_code == 200, board.content
    parts = {str(row["id"]): row["atlante_part"] for row in board.data["issues"]}
    assert parts[str(issue.id)] == "adesso"
