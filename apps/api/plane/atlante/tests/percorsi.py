# Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Shared helpers for the end-to-end paths (giro all'indietro del revisore delle regole, 9 November 2026).

A path creates a project from a template through Plane's and Atlante's addresses, then takes tasks from the first
phase to Fatto calling the same addresses the interface calls, and at every step reads what the people see: Home,
Il tuo lavoro (list, board, calendar), the calendar of the project, the Sfera di cristallo, Notifiche and the
Storico of the task. Only invented people and clients (emails @esempio.it).

The clock is frozen on a fixed day and moved by hand (`World.go`), so the paths never depend on the day they run:
Django's `timezone.now` is replaced for the whole test, and every rule of Atlante reads its day from it."""

from contextlib import contextmanager
from datetime import date, datetime, time, timedelta
from types import SimpleNamespace
from unittest import mock
from zoneinfo import ZoneInfo

from rest_framework.test import APIClient

from plane.atlante import tasks as background
from plane.atlante.models import PhaseBinding
from plane.atlante.tests.conftest import ADMIN, MEMBER
from plane.db.models import Issue, IssueAssignee, User, WorkspaceMember

ROME = ZoneInfo("Europe/Rome")
SLUG = "spazio-prova"
ATLANTE = f"/api/atlante/workspaces/{SLUG}"
PLANE = f"/api/workspaces/{SLUG}"


class Clock:
    """A clock that stands still on a chosen moment and moves one millisecond at every reading, so the rows keep the
    order they were made in."""

    def __init__(self, start):
        self.moment = start

    def __call__(self):
        self.moment += timedelta(milliseconds=1)
        return self.moment

    def go(self, day, hour=9, minute=0):
        target = datetime.combine(day, time(hour, minute), tzinfo=ROME)
        assert target >= self.moment, f"the clock only goes forward: {target} < {self.moment}"
        self.moment = target

    def today(self):
        return self.moment.astimezone(ROME).date()


@contextmanager
def frozen(day, hour=9):
    clock = Clock(datetime.combine(day, time(hour, 0), tzinfo=ROME))
    with mock.patch("django.utils.timezone.now", clock):
        yield clock


@contextmanager
def quiet_plane():
    """Plane's background jobs of projects and members (mails, activity): not needed here."""
    with (
        mock.patch("plane.app.views.project.base.model_activity"),
        mock.patch("plane.app.views.project.base.base_host", return_value="http://testserver"),
        mock.patch("plane.app.views.project.member.project_add_user_email"),
        mock.patch("plane.app.views.project.member.base_host", return_value="http://testserver"),
    ):
        yield


def text(pieces):
    """The sentence of a notice or of the Home, from its pieces [[text, style], ...]."""
    return "".join(piece[0] for piece in pieces)


class World:
    """The invented agency of a path: people, clients, projects and the addresses they use."""

    def __init__(self, team, clock):
        self.team, self.clock, self.ws = team, clock, team.ws
        self._clients = {}
        self.people = {"admin": team.admin}

    # People and time

    def person(self, handle, name, role=MEMBER):
        user = User.objects.create(
            email=f"{handle}@esempio.it", username=f"u-{handle}", first_name=name, display_name=handle
        )
        user.set_password("password-di-prova")
        user.save()
        WorkspaceMember.objects.create(workspace=self.ws, member=user, role=role)
        self.people[handle] = user
        return user

    def __getattr__(self, name):
        people = self.__dict__.get("people", {})
        if name in people:
            return people[name]
        raise AttributeError(name)

    def as_(self, user):
        if user.id not in self._clients:
            client = APIClient()
            client.force_authenticate(user=user)
            self._clients[user.id] = client
        return self._clients[user.id]

    def go(self, day, hour=9, minute=0):
        self.clock.go(day, hour, minute)

    def today(self):
        return self.clock.today()

    def morning(self, day):
        """The jobs of every morning (plane/celery.py): the client's approvals, then the automatic rules."""
        self.go(day, 7, 15)
        done = background.client_approvals()
        background.automatic_rules()
        self.go(day, 9, 0)
        return done

    # Clients and projects, from the addresses of the interface

    def client(self, name, code, rounds, color="#E5484D"):
        response = self.as_(self.admin).post(
            f"{ATLANTE}/clients/",
            {"name": name, "code": code, "color": color, "included_revisions": rounds},
            format="json",
        )
        assert response.status_code == 201, response.content
        return response.data["id"]

    def project(self, template, name, identifier, account, members, roles, client_id=None):
        """Nuovo progetto (Plane's window with the Account), the people, the template, the roles, the client."""
        admin = self.as_(self.admin)
        with quiet_plane():
            response = admin.post(
                f"{PLANE}/projects/",
                {"name": name, "identifier": identifier, "network": 2, "atlante_account": str(account.id)},
                format="json",
            )
            assert response.status_code == 201, response.content
            project_id = response.data["id"]
            others = [person for person in members if person.id != account.id]
            if others:
                added = admin.post(
                    f"{PLANE}/projects/{project_id}/members/",
                    {"members": [{"member_id": str(person.id), "role": MEMBER} for person in others]},
                    format="json",
                )
                assert added.status_code == 201, added.content
        applied = admin.post(f"{ATLANTE}/projects/{project_id}/modello/", {"template": template}, format="json")
        assert applied.status_code == 200, applied.content
        for role, people in roles.items():
            put = admin.put(
                f"{ATLANTE}/projects/{project_id}/ruoli/",
                {"role": role, "member_ids": [str(person.id) for person in people]},
                format="json",
            )
            assert put.status_code == 200, put.content
        if client_id:
            linked = admin.put(f"{ATLANTE}/projects/{project_id}/client/", {"client_id": client_id}, format="json")
            assert linked.status_code == 200, linked.content
        states = {
            binding.phase: binding.state
            for binding in PhaseBinding.objects.filter(project_id=project_id).select_related("state")
        }
        return SimpleNamespace(
            id=project_id,
            identifier=identifier,
            states=states,
            plane=f"{PLANE}/projects/{project_id}",
            atlante=f"{ATLANTE}/projects/{project_id}",
        )

    # Tasks, from the addresses of the interface

    def new_task(self, by, project, name, **data):
        response = self.as_(by).post(f"{project.plane}/issues/", {"name": name, **data}, format="json")
        assert response.status_code == 201, response.content
        return Issue.objects.get(pk=response.data["id"])

    def patch(self, by, project, issue, **data):
        response = self.as_(by).patch(f"{project.plane}/issues/{issue.id}/", data, format="json")
        assert response.status_code == 204, response.content
        return Issue.objects.get(pk=issue.pk)

    def move(self, by, project, issue, phase):
        """The card dragged to another phase of the board (Plane's own address)."""
        return self.patch(by, project, issue, state_id=str(project.states[phase].id))

    def choices(self, by, project, issue, **data):
        response = self.as_(by).patch(f"{project.atlante}/issues/{issue.id}/scelte/", data, format="json")
        assert response.status_code == 200, response.content
        return response.data

    def passa(self, by, project, issue):
        """ "Passa a <fase dopo>" of the sheet, the same as "ho finito" in the Home and in Il tuo lavoro."""
        response = self.as_(by).post(f"{project.atlante}/issues/{issue.id}/scheda/", {"azione": "passa"}, format="json")
        assert response.status_code == 200, response.content
        return Issue.objects.get(pk=issue.pk), response.data

    def passa_refused(self, by, project, issue):
        response = self.as_(by).post(f"{project.atlante}/issues/{issue.id}/scheda/", {"azione": "passa"}, format="json")
        assert response.status_code == 400, response.content
        return response.data["error"]

    def sheet(self, by, project, issue):
        response = self.as_(by).get(f"{project.atlante}/issues/{issue.id}/scheda/")
        assert response.status_code == 200, response.content
        return response.data

    def approval(self, by, project, issue, **data):
        url = f"{project.atlante}/issues/{issue.id}/approvazione/"
        if not data:
            response = self.as_(by).get(url)
        else:
            response = self.as_(by).post(url, data, format="json")
        assert response.status_code == 200, response.content
        return Issue.objects.get(pk=issue.pk), response.data["approval"]

    def approval_refused(self, by, project, issue, **data):
        response = self.as_(by).post(f"{project.atlante}/issues/{issue.id}/approvazione/", data, format="json")
        assert response.status_code == 400, response.content
        return response.data["error"]

    def reviews(self, by, project, issue, **data):
        url = f"{project.atlante}/issues/{issue.id}/revisioni/"
        response = self.as_(by).post(url, data, format="json") if data else self.as_(by).get(url)
        assert response.status_code == 200, response.content
        return response.data["reviews"]

    def reviews_refused(self, by, project, issue, **data):
        response = self.as_(by).post(f"{project.atlante}/issues/{issue.id}/revisioni/", data, format="json")
        assert response.status_code == 400, response.content
        return response.data["error"]

    def materials(self, by, project, issue, **data):
        response = self.as_(by).post(f"{project.atlante}/issues/{issue.id}/materiali/", data, format="json")
        assert response.status_code == 200, response.content
        return Issue.objects.get(pk=issue.pk), response.data["materials"]

    def closing(self, by, project, issue, before, after="fatto"):
        states = project.states
        response = self.as_(by).get(
            f"{project.atlante}/issues/{issue.id}/chiusura/?da={states[before].id}&a={states[after].id}"
        )
        assert response.status_code == 200, response.content
        return response.data

    def look_and_fix(self, project, issue, reviewers, fixer, corrections=()):
        """Revisione interna: the reviewers look ("Visto"), the first writes the corrections, who corrects ticks
        them."""
        first, *others = reviewers
        for words, reference in corrections:
            self.reviews(first, project, issue, azione="correzione", testo=words, riferimento=reference)
        for reviewer in reviewers:
            self.reviews(reviewer, project, issue, azione="visto")
        data = self.reviews(fixer, project, issue)
        for block in data["blocks"]:
            if block["current"]:
                for row in block["corrections"]:
                    if not row["done_at"]:
                        self.reviews(fixer, project, issue, azione="fatta", correzione=row["id"], fatta=True)
        return data

    # What the people see

    def home(self, user):
        response = self.as_(user).get(f"{ATLANTE}/home/")
        assert response.status_code == 200, response.content
        return response.data

    def your_work(self, viewer, person=None):
        person = person or viewer
        response = self.as_(viewer).get(f"{ATLANTE}/il-tuo-lavoro/{person.id}/")
        assert response.status_code == 200, response.content
        return response.data

    def board(self, viewer, person=None):
        person = person or viewer
        response = self.as_(viewer).get(f"{ATLANTE}/il-tuo-lavoro/{person.id}/bacheca/")
        assert response.status_code == 200, response.content
        return response.json()

    def your_calendar(self, viewer, first, last, which="consegna", person=None):
        person = person or viewer
        response = self.as_(viewer).get(
            f"{ATLANTE}/il-tuo-lavoro/{person.id}/calendario/?da={first}&a={last}&date={which}"
        )
        assert response.status_code == 200, response.content
        return response.data

    def project_calendar(self, viewer, project, first, last, which="pubblicazione"):
        response = self.as_(viewer).get(f"{project.atlante}/calendario/?da={first}&a={last}&date={which}")
        return response

    def sfera(self, viewer):
        return self.as_(viewer).get(f"{ATLANTE}/sfera/")

    def sfera_calendar(self, viewer, first, last, which="pubblicazione"):
        return self.as_(viewer).get(f"{ATLANTE}/sfera/calendario/?da={first}&a={last}&date={which}")

    def notices(self, user, issue=None, **query):
        """The unread rows of the page Notifiche (kind, sentence), newest first; with `issue` only that task's."""
        query.setdefault("stato", "non_lette")
        params = "&".join(f"{key}={value}" for key, value in query.items())
        response = self.as_(user).get(f"{ATLANTE}/notifiche/" + (f"?{params}" if params else ""))
        assert response.status_code == 200, response.content
        rows = response.data["rows"]
        if issue is not None:
            rows = [row for row in rows if row["issue"]["id"] == str(issue.id)]
        return [(row["kind"], text(row["text"])) for row in rows]

    def notice_count(self, user):
        response = self.as_(user).get(f"{ATLANTE}/notifiche/conto/")
        assert response.status_code == 200, response.content
        return response.data

    def read_all(self, *users):
        for user in users:
            response = self.as_(user).post(f"{ATLANTE}/notifiche/lette/", {"scheda": "tutte"}, format="json")
            assert response.status_code == 200, response.content

    def history(self, viewer, project, issue):
        """The Storico of the task: Atlante's lines (author, sentence), oldest first."""
        response = self.as_(viewer).get(f"{project.plane}/issues/{issue.id}/history/?activity_type=issue-property")
        assert response.status_code == 200, response.content
        lines = []
        for row in response.data:
            if str(row.get("field") or "").startswith("atlante"):
                actor = (row.get("actor_detail") or {}).get("first_name") or ""
                lines.append((actor, row.get("comment") or ""))
        return lines

    # Duplica (compito 03, pezzo 8)

    def duplicate(self, by, project, issue, into=None):
        """ "Duplica" of the menu of the card, or "Duplica in un altro progetto": (the copy, what the notice says)."""
        body = {"progetto": str(into.id)} if into is not None else {}
        response = self.as_(by).post(f"{project.atlante}/issues/{issue.id}/duplica/", body, format="json")
        assert response.status_code == 201, response.content
        return Issue.objects.get(pk=response.data["id"]), response.data

    def duplicate_refused(self, by, project, issue, into=None):
        body = {"progetto": str(into.id)} if into is not None else {}
        response = self.as_(by).post(f"{project.atlante}/issues/{issue.id}/duplica/", body, format="json")
        assert response.status_code in (400, 403, 404), response.content
        return response.status_code

    def duplicate_projects(self, by, project, issue):
        response = self.as_(by).get(f"{project.atlante}/issues/{issue.id}/duplica/")
        assert response.status_code == 200, response.content
        return [row["name"] for row in response.data["projects"]]

    def undo_copy(self, by, copy):
        """ "Annulla" of the notice of the copy."""
        url = f"{ATLANTE}/projects/{copy.project_id}/issues/{copy.id}/duplica/annulla/"
        return self.as_(by).post(url, {}, format="json")

    def duplicate_project(self, by, project, **body):
        """The window "Duplica progetto": what it proposes, then the new project with the choices in `body`."""
        url = f"{project.atlante}/duplica/"
        form = self.as_(by).get(url)
        assert form.status_code == 200, form.content
        proposed = {"nome": form.data["name"], "codice": form.data["code"], "cliente": form.data["client_id"]}
        response = self.as_(by).post(url, {**proposed, **body}, format="json")
        assert response.status_code == 201, response.content
        project_id = response.data["id"]
        states = {
            binding.phase: binding.state
            for binding in PhaseBinding.objects.filter(project_id=project_id).select_related("state")
        }
        new = SimpleNamespace(
            id=project_id,
            identifier=response.data["identifier"],
            states=states,
            plane=f"{PLANE}/projects/{project_id}",
            atlante=f"{ATLANTE}/projects/{project_id}",
        )
        return new, form.data, response.data

    def projects_list(self, viewer):
        response = self.as_(viewer).get(f"{ATLANTE}/progetti/")
        assert response.status_code == 200, response.content
        return response.data


# Reading the answers


def row(rows, issue):
    """The row of a task in a list of rows (Home, Il tuo lavoro, calendars), or None."""
    found = [item for item in rows if str(item.get("id")) == str(issue.id)]
    return found[0] if found else None


def home_rows(home, issue):
    """Where the task is in the Home of a person: (group, part, note) of "Da fare", or "fatte" for "Fatte oggi"."""
    if row(home["done_today"], issue):
        return "fatte"
    found = row(home["mine"], issue)
    return (found["bucket"], found["part"], found["note"]) if found else None


def executors(issue):
    return set(IssueAssignee.objects.filter(issue=issue).values_list("assignee_id", flat=True))


def working(day, days):
    from plane.atlante.working_days import add_working_days

    return add_working_days(day, days)


def iso(day):
    return day.isoformat() if isinstance(day, date) else day


# A step of a path, the same checks for every template


def phase_key(project, issue):
    issue = Issue.objects.get(pk=issue.pk)
    return {state.id: key for key, state in project.states.items()}[issue.state_id]


def sfera_moment(world, viewer, issue):
    response = world.sfera(viewer)
    assert response.status_code == 200, response.content
    found = [item for item in response.json()["issues"] if item["id"] == str(issue.id)]
    return found[0]["atlante_moment"] if found else None


def check_turn(world, project, issue, phase, people, due, moment, mover=None, outsider=None, told=True):
    """The task is in `phase`, done by `people`, due on `due`, in the `moment` column of the Sfera. Who does the phase
    has it in Il tuo lavoro and is told "Tocca a te" (not the one who moved it, who already knows); an outsider of
    the project sees nothing and gets nothing."""
    issue = Issue.objects.get(pk=issue.pk)
    assert phase_key(project, issue) == phase
    assert executors(issue) == {person.id for person in people}, (phase, executors(issue))
    assert issue.target_date == due, (phase, issue.target_date, due)
    assert sfera_moment(world, world.admin, issue) == moment, (phase, moment)
    name = project.states[phase].name
    for person in people:
        found = row(world.your_work(person)["rows"], issue)
        assert found is not None and found["part"] == "adesso", (phase, person.first_name)
        if told and (mover is None or person.id != mover.id):
            assert ("tocca_a_te", f"Tocca a te: {issue.name}, fase {name}.") in world.notices(person, issue), (
                phase,
                person.first_name,
            )
    if outsider is not None:
        assert row(world.your_work(outsider)["rows"], issue) is None
        assert world.notices(outsider) == []
        if people:  # looking at the work of who does it: the task of a project not hers is not there
            assert row(world.your_work(outsider, people[0])["rows"], issue) is None
    return issue
