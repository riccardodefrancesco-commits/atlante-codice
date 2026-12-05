# Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Revisore delle regole, giro di fine 0.5 (23 November 2026), parte B: paths through the pieces that arrived after
the review of 9 November, with the same look at the six places at every step (the Walker of
test_fine05_percorso_modelli.py: Home, Il tuo lavoro, calendars, Sfera, Notifiche, Storico).

- Pezzo 8, Duplicare (docs/proposta-chiudere-e-duplicare.md, second part, with the choices of 13, 15 and 16
  November in docs/decisioni.md): a task duplicated in the middle of its life and the copy taken to Fatto, while the
  task it comes from goes on to Fatto too; "Annulla la copia" from the menu, without the two minutes; a project
  duplicated with its open tasks and its copied task taken to Fatto.
- Pezzo 9, Bacheca di reparto (docs/proposta-bacheca-di-reparto.md, checks 1-14, with the choices of 16 November):
  the views of the Sfera, who sees and changes them, a task born from the view in Girato, the editor chosen, the card
  moved and closed from the view, a phase made by hand.
- Sessione di pulizia 0.5 (docs/prove/2026-11-17-pulizia-0.5.md, docs/decisioni.md of 17 November): deleting a video
  takes its cover with it, from every place.
Only invented people and clients."""

from datetime import date, timedelta

import pytest

from plane.atlante.models import TaskDate
from plane.bgtasks.deletion_task import soft_delete_related_objects
from plane.atlante.tests.percorsi import ATLANTE, PLANE, executors, frozen, home_rows, phase_key, row, working
from plane.atlante.tests.test_fine05_percorso_modelli import COVER_PATH, MONDAY, PATHS, PUBLICATION, SHOOTING, Walker
from plane.db.models import Issue, ProjectMember, State

VIEWS = f"{ATLANTE}/sfera/viste/"


def start_video(walker, name="Reel castagne al forno"):
    w, p = walker.w, walker.p
    task = w.new_task(p["smm"], walker.project, name, priority="medium")
    w.choices(p["smm"], walker.project, task, riprese=SHOOTING.isoformat(), pubblicazione=PUBLICATION.isoformat())
    return Issue.objects.get(pk=task.pk)


def walk_until(walker, path, task, mover, stop):
    """The walk of the Walker, stopping before step `stop`."""
    for index in range(stop):
        before = walker.people_of(path[index - 1][1]) if index else []
        kept = [person for person in walker.people_of(path[index][1]) if person in before]
        task = walker.look(path, index, task, mover=mover, kept=kept)
        walker.w.go(working(walker.w.today(), 1))
        task, mover = walker.forward(path, index, task)
    return task, mover


@pytest.mark.django_db
def test_a_task_duplicated_in_the_review_and_its_source_both_reach_fatto(team):
    with frozen(MONDAY) as clock:
        walker = Walker(team, clock, "video")
        w, p, project = walker.w, walker.p, walker.project
        path = PATHS["video"]
        source = start_video(walker)
        source, mover = walk_until(walker, path, source, p["smm"], 5)  # In Revisione interna, Edda corrects
        assert phase_key(project, source) == "revisione_interna"
        w.patch(p["acc"], project, source, priority="high")
        w.read_all(*walker.team)
        state, due, dates = (
            source.state_id,
            Issue.objects.get(pk=source.pk).target_date,
            set(TaskDate.objects.filter(issue=source).values_list("kind", "day")),
        )

        # Edda duplicates it from the menu of the card: Script, of the social media manager, without dates.
        copy, notice = w.duplicate(p["ed"], project, source)
        assert notice["phase"] == "Script" and copy.name == f"{source.name} (copia)"
        assert phase_key(project, copy) == "script" and executors(copy) == {p["smm"].id}
        assert copy.target_date is None and not TaskDate.objects.filter(issue=copy).exists()
        assert copy.priority == "high"  # type of work and urgency are copied (proposal, table)
        assert w.reviews(p["smm"], project, copy) is None  # no reviews, no rounds
        assert w.notices(p["smm"], copy) == [("tocca_a_te", f"Tocca a te: {copy.name}, fase Script.")]
        found = row(w.your_work(p["smm"])["rows"], copy)
        assert found["part"] == "adesso" and found["group"] == "senza"  # "Senza consegna"
        assert home_rows(w.home(p["smm"]), copy) is None  # no delivery: not among the days of the Home
        (cover,) = Issue.issue_objects.filter(parent=copy)
        assert cover.name == f"Copertina: {copy.name}" and executors(cover) == {p["gr"].id}
        assert row(w.sfera(p["pm"]).json()["issues"], copy)["atlante_moment"] == "da_iniziare"
        assert w.notices(p["out"]) == [] and row(w.your_work(p["out"])["rows"], copy) is None
        # The source did not move.
        source.refresh_from_db()
        assert (source.state_id, source.target_date) == (state, due)
        assert set(TaskDate.objects.filter(issue=source).values_list("kind", "day")) == dates
        assert executors(source) == {p["ed"].id}
        w.read_all(*walker.team)

        # The copy gets its dates the usual way and goes all its path to Fatto, seen everywhere at every step.
        w.choices(p["smm"], project, copy, riprese=(SHOOTING + timedelta(days=21)).isoformat())
        walker.seen_lines, walker.editor_chosen = 0, False
        copy, copy_mover = walker.walk(path, copy, p["smm"], told_first=False)
        walker.done(copy, copy_mover, path[-1][0])
        walker.seen_lines = 0
        cover, cover_mover = walker.walk(COVER_PATH, cover, None, told_first=False)
        walker.done(cover, cover_mover, COVER_PATH[-1][0])

        # And the source goes on from Revisione interna to Fatto, as if nothing happened.
        walker.seen_lines, walker.editor_chosen = len(w.history(p["acc"], project, source)), True
        source, mover = walker.walk(path, source, None, told_first=False, start=5, kept_first=[])
        walker.done(source, mover, path[-1][0])


@pytest.mark.django_db
def test_annulla_la_copia_from_the_menu_and_a_deleted_video_takes_its_cover(team):
    with frozen(MONDAY) as clock:
        walker = Walker(team, clock, "video")
        w, p, project = walker.w, walker.p, walker.project
        source = start_video(walker)
        w.read_all(*walker.team)
        copy, _ = w.duplicate(p["smm"], project, source)
        (cover,) = Issue.issue_objects.filter(parent=copy)
        url = f"{ATLANTE}/projects/{project.id}/issues/{copy.id}/duplica/annulla/"
        # Two hours later: no limit of time any more, while nobody has worked on it (Rick, 15 November).
        w.go(MONDAY, 11)
        assert w.as_(p["smm"]).get(url).data == {"can": True}
        assert w.as_(p["acc"]).get(url).data == {"can": False}  # only who made it
        assert w.undo_copy(p["acc"], copy).status_code == 403
        assert w.undo_copy(p["smm"], copy).status_code == 200
        assert not Issue.issue_objects.filter(pk__in=[copy.pk, cover.pk]).exists()
        for person in walker.team:
            assert w.notices(person, copy) == [] and w.notices(person, cover) == []
            assert row(w.your_work(person)["rows"], copy) is None and row(w.your_work(person)["rows"], cover) is None
        assert row(w.sfera(p["pm"]).json()["issues"], copy) is None
        assert row(w.sfera(p["pm"]).json()["issues"], cover) is None

        # Somebody else gives the copy a better title: from then on it is a task like the others.
        second, _ = w.duplicate(p["smm"], project, source)
        w.patch(p["acc"], project, second, name="Reel castagne, seconda parte")
        assert w.as_(p["smm"]).get(f"{ATLANTE}/projects/{project.id}/issues/{second.id}/duplica/annulla/").data == {
            "can": False
        }
        refused = w.undo_copy(p["smm"], second)
        assert refused.status_code == 400
        assert refused.data["error"] == "Sulla copia qualcuno ha già lavorato: adesso è una task come le altre."

        # Sessione di pulizia (point 9): "Elimina" of a video takes its cover too, from every place.
        (second_cover,) = Issue.issue_objects.filter(parent=second)
        w.read_all(*walker.team)
        response = w.as_(w.admin).delete(f"{project.plane}/issues/{second.id}/")
        assert response.status_code == 204, response.content
        # Plane's worker takes the sub-tasks away a moment later (bgtasks/deletion_task.py); here it runs by hand.
        soft_delete_related_objects("db", "issue", second.pk)
        assert not Issue.issue_objects.filter(pk__in=[second.pk, second_cover.pk]).exists()
        for person in walker.team:
            assert row(w.your_work(person)["rows"], second_cover) is None
            assert home_rows(w.home(person), second_cover) is None
            assert w.notices(person, second_cover) == []
        assert row(w.sfera(p["pm"]).json()["issues"], second_cover) is None
        cal = w.project_calendar(p["acc"], project, "2026-11-01", "2026-12-31", "consegna").data["entries"]
        assert str(second_cover.id) not in {e["id"] for e in cal}
        # The source is where it was.
        assert phase_key(project, source) == "script" and executors(source) == {p["smm"].id}


@pytest.mark.django_db
def test_a_duplicated_project_and_its_copied_task_reach_fatto(team):
    with frozen(MONDAY) as clock:
        walker = Walker(team, clock, "brand")
        w, p, project = walker.w, walker.p, walker.project
        path = PATHS["brand"]
        # A guest of the client in the source project: guests are never copied (13 November, choice 6).
        guest = w.person("ospite-brand", "Olimpia", role=5)
        response = w.as_(w.admin).post(
            f"{project.plane}/members/", {"members": [{"member_id": str(guest.id), "role": 5}]}, format="json"
        )
        assert response.status_code == 201, response.content
        done = w.new_task(p["acc"], project, "Marchio vecchio", priority="medium")
        w.move(p["acc"], project, done, "fatto")
        task = w.new_task(p["acc"], project, "Marchio nuovo", priority="medium")
        task, _ = walk_until(walker, path, task, p["acc"], 2)  # waiting for the client's yes on the analysis
        assert phase_key(project, task) == "ok_analisi"
        w.read_all(*walker.team)

        # Lia, project manager, duplicates it with "Task aperte": the open task restarts, the done one is not there.
        new, form, made = w.duplicate_project(p["pm"], project, task=True)
        assert form["open_tasks"] == 1 and made["tasks"] == 1 and form["has_account"] is True
        (copy,) = Issue.issue_objects.filter(project_id=new.id)
        assert copy.name == "Marchio nuovo" and phase_key(new, copy) == "brief" and copy.target_date is None
        assert executors(copy) == {p["acc"].id}
        assert ProjectMember.objects.get(project_id=new.id, member=p["pm"]).role == 20  # who duplicates is admin
        assert not ProjectMember.objects.filter(project_id=new.id, member=guest).exists()
        url = f"{ATLANTE}/projects/{new.id}/issues/{copy.id}/duplica/annulla/"
        assert w.as_(p["pm"]).get(url).data == {"can": False}  # tasks of a duplicated project: no "Annulla la copia"
        assert all(w.notices(person) == [] for person in walker.team)  # no notice task by task
        found = row(w.your_work(p["acc"])["rows"], copy)
        assert found["part"] == "adesso" and found["group"] == "senza"

        # The copy goes its way to Fatto in the new project, by the same rules, seen everywhere.
        walker.project, walker.seen_lines = new, 0
        copy, mover = w.passa(p["acc"], new, copy)
        copy, mover = walker.walk(path, copy, p["acc"], start=1, kept_first=[])
        walker.done(copy, mover, path[-1][0])
        # The source project is as before: its task still waits for the client.
        assert phase_key(project, Issue.objects.get(pk=task.pk)) == "ok_analisi"
        assert Issue.issue_objects.filter(project_id=project.id).count() == 2


def make_view(w, user, **body):
    response = w.as_(user).post(VIEWS, body, format="json")
    return response


@pytest.mark.django_db
def test_produzione_video_from_a_view_of_the_sfera(team):
    with frozen(MONDAY) as clock:
        walker = Walker(team, clock, "video")
        w, p, project = walker.w, walker.p, walker.project
        # A Post project of the same client, where Lia is project manager too: not a place for a video.
        posts = w.project(
            "post",
            "Panificio Sole - social",
            "PNSS",
            p["acc"],
            [p["acc"], p["pm"], p["smm"]],
            {
                "project_manager": [p["pm"]],
                "social_media_manager": [p["smm"]],
            },
            walker.client,
        )
        settings = {"workType": "video", "columns": "fasi", "rows": "persona", "layout": "bacheca"}

        # Check 1 and the choices of 16 November: "Salva come nuova vista" starts from "Solo io".
        made = make_view(w, p["pm"], name="Produzione video", access="io", settings=settings)
        assert made.status_code == 201, made.content
        view = made.data
        assert view["settings"]["columns"] == "fasi" and view["settings"]["rows"] == "persona"
        assert [v["name"] for v in w.as_(w.admin).get(VIEWS).data["views"]] == []  # not even the admin sees it
        assert w.as_(p["smm"]).get(VIEWS).status_code == 403  # who does not see the Sfera has no views
        assert make_view(w, p["pm"], name="Tutto il lavoro", settings=settings).status_code == 400
        assert make_view(w, p["pm"], name="produzione VIDEO", settings=settings).status_code == 400
        # Shared with who sees the Sfera: the admin sees it and can change it, but not who sees it.
        changed = w.as_(p["pm"]).patch(f"{VIEWS}{view['id']}/", {"access": "sfera"}, format="json")
        assert changed.status_code == 200 and changed.data["access"] == "sfera"
        seen = w.as_(w.admin).get(VIEWS).data["views"]
        assert [(v["name"], v["can_edit"], v["mine"]) for v in seen] == [("Produzione video", True, False)]
        refused = w.as_(w.admin).patch(f"{VIEWS}{view['id']}/", {"access": "io"}, format="json")
        assert refused.status_code == 400
        # Plane's own views of the workspace never show it.
        plane_views = w.as_(w.admin).get(f"{PLANE}/views/")
        assert plane_views.status_code == 200
        assert all(str(v["id"]) != view["id"] for v in plane_views.json())

        # Check 4: a task from the view. Only the projects of videos where she can make tasks; the + of Girato.
        where = w.as_(p["pm"]).get(f"{ATLANTE}/sfera/progetti/?tipo=video")
        assert where.status_code == 200 and where.data["project_ids"] == [str(project.id)]
        assert str(posts.id) not in where.data["project_ids"]
        girato = where.data["phase_states"][str(project.id)]["girato"]
        task = w.new_task(p["pm"], project, "Reel mercato del sabato", priority="medium", state_id=girato)
        task = Issue.objects.get(pk=task.pk)
        assert phase_key(project, task) == "girato" and executors(task) == {p["lead"].id}
        assert task.target_date == working(MONDAY, 7)  # Standard, from today
        (cover,) = Issue.issue_objects.filter(parent=task)  # the cover is born with the video, also here
        assert executors(cover) == {p["gr"].id}
        assert ("tocca_a_te", f"Scegli editor e urgenza: {task.name}, fase Girato.") in w.notices(p["lead"], task)
        # Check 9: in the view, column Girato, row of Cosimo, with the yellow label.
        board = w.sfera(p["pm"]).json()
        card = row(board["issues"], task)
        assert (card["atlante_phase"], card["assignee_ids"], card["atlante_choose_role"]) == (
            "girato",
            [str(p["lead"].id)],
            "editor",
        )
        keys = [column["key"] for column in board["phases"]["video"]]
        assert keys.index("girato") + 1 == keys.index("montaggio")
        # The lead videomaker chooses: the label and the notice go away (16 November).
        w.go(MONDAY, 10)
        w.choices(p["lead"], project, task, editor=[str(p["ed"].id)])
        assert w.notices(p["lead"], task) == []
        assert row(w.sfera(p["pm"]).json()["issues"], task)["atlante_choose_role"] is None
        assert row(w.your_work(p["ed"])["rows"], task)["part"] == "arrivo"

        # Check 10: dragged from Girato to In montaggio in the view, same rules as the board of the project.
        targets = w.sfera(p["pm"]).json()["phase_states"][str(project.id)]
        task = w.patch(p["pm"], project, task, state_id=targets["montaggio"])
        assert phase_key(project, task) == "montaggio" and executors(task) == {p["ed"].id}
        assert ("tocca_a_te", f"Tocca a te: {task.name}, fase In montaggio.") in w.notices(p["ed"], task)
        assert row(w.your_work(p["ed"])["rows"], task)["part"] == "adesso"
        assert Issue.objects.get(pk=cover.pk).target_date == task.target_date

        # Check 14: a phase made by hand in the project, after In montaggio, has its own column there.
        montaggio = State.objects.get(pk=targets["montaggio"])
        after = State.objects.filter(project_id=project.id, sequence__gt=montaggio.sequence).order_by("sequence")
        sequence = (montaggio.sequence + after.first().sequence) / 2
        made = w.as_(w.admin).post(
            f"{project.plane}/states/",
            {"name": "Color grading", "color": "#F59E0B", "group": "started", "sequence": sequence},
            format="json",
        )
        assert made.status_code in (200, 201), made.content
        # A new state goes at the end; the admin drags it after In montaggio (Plane saves the new sequence).
        moved = w.as_(w.admin).patch(
            f"{project.plane}/states/{made.json()['id']}/", {"sequence": sequence}, format="json"
        )
        assert moved.status_code == 200, moved.content
        task = w.patch(p["pm"], project, task, state_id=str(made.json()["id"]))
        keys = [column["key"] for column in w.sfera(p["pm"]).json()["phases"]["video"]]
        assert keys.index("stato:color grading") == keys.index("montaggio") + 1, keys
        task = w.patch(p["pm"], project, task, state_id=targets["montaggio"])

        # Check 12: closed in Fatto from the view: the yellow notice lists what it skipped; Annulla brings it back.
        closing = w.closing(p["pm"], project, task, "montaggio")
        assert closing["in_order"] is False and "Approvazione cliente" in closing["skipped"]
        assert closing["subtasks"] == 1  # the cover is still to do
        task = w.patch(p["pm"], project, task, state_id=targets["fatto"])
        assert task.completed_at is not None
        assert row(w.sfera(p["pm"]).json()["issues"], task)["atlante_moment"] == "fatto"
        task = w.patch(p["pm"], project, task, state_id=targets["montaggio"])
        assert phase_key(project, task) == "montaggio" and executors(task) == {p["ed"].id}

        # "Elimina" of the view: gone for everybody; the tasks are where they were.
        assert w.as_(w.admin).delete(f"{VIEWS}{view['id']}/").status_code == 204
        assert w.as_(p["pm"]).get(VIEWS).data["views"] == []
        assert phase_key(project, Issue.objects.get(pk=task.pk)) == "montaggio"


@pytest.mark.django_db
def test_what_a_copy_keeps_and_how_its_delivery_comes(team):
    """docs/proposta-chiudere-e-duplicare.md, table "Si copia": the responsible, the urgency, the sub-tasks all to do;
    docs/decisioni.md, 13 November (choice 1): the copy is born without a delivery, which comes "con le regole di
    sempre: quando si mette la data della fase (Riprese, Pubblicazione), quando cambia l'urgenza, o al passaggio alla
    fase dopo". A video in Script without the date of the shooting counts its urgency (Standard, 7 working days)."""
    with frozen(MONDAY) as clock:
        walker = Walker(team, clock, "video")
        w, p, project = walker.w, walker.p, walker.project
        source = start_video(walker)
        # The responsible chosen on the task: Lia instead of the Account; a sub-task of the team, already done.
        w.choices(p["acc"], project, source, responsabile=str(p["pm"].id))
        done_state = project.states["fatto"]
        sub = w.new_task(p["smm"], project, "Testi dei sottotitoli", parent=str(source.id), state_id=str(done_state.id))
        copy, _ = w.duplicate(p["smm"], project, source)
        from plane.atlante.models import TaskRole

        assert list(TaskRole.objects.filter(issue=copy, role="responsabile").values_list("member_id", flat=True)) == [
            p["pm"].id
        ]
        names = sorted(Issue.issue_objects.filter(parent=copy).values_list("name", flat=True))
        assert names == sorted([f"Copertina: {copy.name}", sub.name])
        copied_sub = Issue.issue_objects.get(parent=copy, name=sub.name)
        assert copied_sub.state.group not in ("completed", "cancelled") and copied_sub.target_date is None
        assert copy.target_date is None
        # The date of the phase comes: the delivery comes (two working days before the shooting).
        w.choices(p["smm"], project, copy, riprese="2026-11-20")
        assert Issue.objects.get(pk=copy.pk).target_date == working(date(2026, 11, 20), -2)


@pytest.mark.django_db
@pytest.mark.parametrize("copied", [True, False])
def test_the_delivery_of_a_script_without_the_shooting_follows_the_urgency(team, copied):
    """docs/decisioni.md, 13 November, choice 1 of pezzo 8 (confirmed on 15 November): the copy is born without a
    Consegna, which comes "con le regole di sempre: quando si mette la data della fase (Riprese, Pubblicazione),
    quando cambia l'urgenza, o al passaggio alla fase dopo"; specifica 08, section 9: the urgency fixes the
    delivery. A video in Script without the date of the shooting counts its urgency (Standard: 7 working days, as
    test_percorso_video checks at the creation). Changing the urgency of such a script, copied or not, must count
    the delivery again (Urgente: 1 working day)."""
    with frozen(MONDAY) as clock:
        walker = Walker(team, clock, "video")
        w, p, project = walker.w, walker.p, walker.project
        task = w.new_task(p["smm"], project, "Puntata del lunedì", priority="medium")
        if copied:
            task, _ = w.duplicate(p["smm"], project, task)
            assert task.target_date is None
        else:
            assert task.target_date == working(MONDAY, 7)
        task = w.patch(p["acc"], project, task, priority="urgent")
        # The Script's rule is the date of the shooting, missing: the urgency counts, from today for a copy.
        assert task.target_date == working(MONDAY, 1)
