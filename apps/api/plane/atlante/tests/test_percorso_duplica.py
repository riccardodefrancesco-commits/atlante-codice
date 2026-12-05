# Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""End-to-end paths with "Duplica" (compito 03, pezzo 8), on the worlds of the Video and of the Brand paths of the
rules reviewer: a task duplicated in the middle of its life starts its own path from the first phase, with the
people of the roles and without dates, and the task it comes from goes on as if nothing happened; a project
duplicated with its open tasks works by the same rules as the one it comes from.
Rules: docs/proposta-chiudere-e-duplicare.md, second part, with its table and its eight controls."""

from datetime import date

import pytest

from plane.atlante.models import TaskDate
from plane.atlante.tests.percorsi import World, check_turn, executors, frozen, home_rows, phase_key, row, working
from plane.atlante.tests.test_percorso_brand import MONDAY as BRAND_MONDAY
from plane.atlante.tests.test_percorso_brand import TITLE as BRAND_TITLE
from plane.atlante.tests.test_percorso_brand import BrandPath
from plane.atlante.tests.test_percorso_video import COVER, MONDAY, TITLE, VideoPath, run_until
from plane.db.models import Issue

COPY = f"{TITLE} (copia)"


@pytest.fixture
def video(team):
    with frozen(MONDAY) as clock:
        yield VideoPath(team, clock)


@pytest.fixture
def brand(team):
    with frozen(BRAND_MONDAY) as clock:
        yield BrandPath(team, clock)


@pytest.mark.django_db
def test_a_video_duplicated_in_montaggio_starts_its_own_path(video):
    path, w, p = video, video.w, video.p
    run_until(path, "shoot")
    source = Issue.objects.get(pk=path.video.pk)
    assert path.state()[0] == "montaggio" and executors(source) == {p["serena"].id}
    delivery, dates = source.target_date, set(TaskDate.objects.filter(issue=source).values_list("kind", "day"))
    assert delivery is not None and len(dates) == 2
    path.everybody_reads()

    # Serena, who is editing, duplicates it from the menu of the card: one click.
    copy, notice = w.duplicate(p["serena"], path.project, source)
    assert notice["code"] == f"ORSV-{copy.sequence_id}" and notice["name"] == COPY
    assert (notice["phase"], notice["project_name"]) == ("Script", None)
    # In the first phase, of the social media manager of the project, without any date.
    assert phase_key(path.project, copy) == "script" and executors(copy) == {p["bruno"].id}
    assert copy.target_date is None and not TaskDate.objects.filter(issue=copy).exists()
    # Bruno is told and has it to do; Serena, who made it, is told nothing and has nothing more to do.
    assert w.notices(p["bruno"], copy) == [("tocca_a_te", f"Tocca a te: {COPY}, fase Script.")]
    assert w.notices(p["serena"], copy) == []
    assert row(w.your_work(p["bruno"])["rows"], copy)["part"] == "adesso"
    # Without a delivery it is not among the days of the Home: it is in Il tuo lavoro, and the notice says it.
    assert home_rows(w.home(p["bruno"]), copy) is None
    # Its cover, made again by the rule for the graphic designer: one, not two.
    covers = list(Issue.issue_objects.filter(parent=copy))
    assert [cover.name for cover in covers] == [f"Copertina: {COPY}"]
    assert executors(covers[0]) == {p["tommaso"].id} and covers[0].target_date is None
    # The history of the copy starts today: nothing of the life of the other one.
    lines = [line for _, line in w.history(p["ottavia"], path.project, copy)]
    assert lines[0].startswith(
        f"ha duplicato ORSV-{source.sequence_id}: la copia riparte dalla fase Script, senza date."
    )
    assert not any("Girato" in line or "In montaggio" in line or "Approvata" in line for line in lines)
    assert w.reviews(p["bruno"], path.project, copy) is None  # no reviews, no rounds of the client
    # Somebody outside the project sees nothing of it.
    assert row(w.your_work(p["nadia"])["rows"], copy) is None and w.notices(p["nadia"]) == []

    # The task it comes from did not move: same phase, same person, same dates, same cover.
    source.refresh_from_db()
    assert path.state()[0] == "montaggio" and executors(source) == {p["serena"].id}
    assert source.target_date == delivery
    assert set(TaskDate.objects.filter(issue=source).values_list("kind", "day")) == dates
    assert [cover.name for cover in Issue.issue_objects.filter(parent=source)] == [COVER]

    # The delivery of the copy comes with the usual rules: the date of the shooting gives the one of the script.
    shooting = date(2026, 11, 20)
    w.choices(p["bruno"], path.project, copy, riprese=shooting.isoformat())
    copy.refresh_from_db()
    assert copy.target_date == date(2026, 11, 18)  # two working days before the shooting, as for every script
    assert home_rows(w.home(p["bruno"]), copy) is None  # still far: not in this week of the Home
    # And it goes its own way: the script to the client, as every video.
    copy, _ = w.passa(p["bruno"], path.project, copy)
    assert phase_key(path.project, copy) == "approvazione_script" and executors(copy) == {p["ottavia"].id}
    _, box = w.approval(p["ottavia"], path.project, copy)
    assert (box["status"], box["used"], box["round"]) == ("da_inviare", 0, 1)  # no round of the other one

    # Only who can create tasks in the project duplicates: not somebody outside it.
    assert w.duplicate_refused(p["nadia"], path.project, source) == 403


@pytest.mark.django_db
def test_annulla_of_a_copy_leaves_no_trace_and_the_other_projects_are_of_the_same_kind(video):
    path, w, p = video, video.w, video.p
    run_until(path, "create")
    path.everybody_reads()
    # A second Video project where Bruno works, and a Post project: only the first is offered.
    second = w.project(
        "video",
        "Orsa Bruna - Video estate",
        "ORSE",
        p["ottavia"],
        [p["ottavia"], p["bruno"], p["marta"]],
        {"social_media_manager": [p["marta"]]},
        path.client_id,
    )
    w.project("post", "Orsa Bruna - Social", "ORSS", p["ottavia"], [p["ottavia"], p["bruno"]], {}, path.client_id)
    assert w.duplicate_projects(p["bruno"], path.project, path.video) == ["Orsa Bruna - Video estate"]

    copy, notice = w.duplicate(p["bruno"], path.project, path.video, into=second)
    assert notice["project_name"] == "Orsa Bruna - Video estate" and notice["code"] == f"ORSE-{copy.sequence_id}"
    # The social media manager of that project, not the one of the project it comes from.
    assert executors(copy) == {p["marta"].id}
    assert w.notices(p["marta"], copy) == [("tocca_a_te", f"Tocca a te: {COPY}, fase Script.")]
    assert row(w.your_work(p["marta"])["rows"], copy) is not None

    # "Annulla": nothing is left, anywhere.
    assert w.undo_copy(p["marta"], copy).status_code == 403  # not hers to undo
    assert w.undo_copy(p["bruno"], copy).status_code == 200
    assert not Issue.objects.filter(pk=copy.pk).exists()
    assert not Issue.objects.filter(project_id=second.id).exists()  # nor its cover
    assert w.notices(p["marta"]) == [] and w.notice_count(p["marta"]) == {"tutte": 0, "menzioni": 0}
    assert row(w.your_work(p["marta"])["rows"], copy) is None
    assert home_rows(w.home(p["marta"]), copy) is None
    assert not any(issue["id"] == str(copy.id) for issue in w.sfera(w.admin).json()["issues"])
    # The task it comes from is where it was.
    assert path.state()[0] == "script" and executors(Issue.objects.get(pk=path.video.pk)) == {p["bruno"].id}


@pytest.mark.django_db
def test_a_brand_project_duplicated_with_its_open_task_follows_the_same_rules(brand):
    path, w = brand, brand.w
    path.to_the_first_ok()  # the task waits for the client's yes on the analysis
    source = Issue.objects.get(pk=path.task.pk)
    assert phase_key(path.project, source) == "ok_analisi" and source.target_date is not None
    w.read_all(path.renata, path.saverio, path.tea)

    # Renata, the Account, duplicates the project with "Task aperte" on: the window proposes name, client and code.
    new, form, made = w.duplicate_project(path.renata, path.project, task=True)
    assert form["name"] == "Atelier Ginestra - Brand (copia)" and form["template"] == "Brand"
    assert form["code"] == "TLRG"  # the first four consonants of the name; free, so without a number
    assert (form["has_account"], form["open_tasks"]) == (True, 1)
    assert (made["name"], made["identifier"], made["tasks"]) == ("Atelier Ginestra - Brand (copia)", "TLRG", 1)

    # The open task restarts from the first phase, of the Account, without dates; nobody is told task by task.
    copy = Issue.issue_objects.get(project_id=new.id)
    assert copy.name == BRAND_TITLE  # in a new project the titles stay as they are
    assert w.notices(path.renata) == [] and w.notices(path.saverio) == []
    path_copy = (new, copy)
    copy = check_turn(w, new, copy, "brief", [path.renata], None, "da_iniziare", mover=path.renata, outsider=path.nadia)
    # The same people in the same roles: the graphic designer has the analysis, with the days of the template.
    w.passa(path.renata, new, copy)
    copy = check_turn(w, new, copy, "analisi", [path.saverio], working(BRAND_MONDAY, 5), "in_lavorazione")
    w.passa(path.saverio, new, copy)
    copy = Issue.objects.get(pk=copy.pk)
    assert phase_key(new, copy) == "ok_analisi" and executors(copy) == {path.renata.id}
    # The same rules: the Brand wants the explicit yes of the client, in the copy too.
    _, box = w.approval(path.renata, new, copy, esito="inviata")
    assert box["consent"] is True
    assert w.approval_refused(path.tea, new, copy, esito="silenzio_assenso") == (
        "Per questo lavoro serve il sì del cliente: niente silenzio-assenso."
    )
    # In the list of projects: a Brand project of the same client, with its one task.
    cards = {card["id"]: card for card in w.projects_list(path.renata)["progetti"]}
    card = cards[str(new.id)]
    assert (card["kind"], card["continuous"], card["done"], card["total"]) == ("Brand", False, 0, 1)
    # The project it comes from is as before.
    source.refresh_from_db()
    assert phase_key(path.project, source) == "ok_analisi"
    assert Issue.issue_objects.filter(project_id=path.project.id).count() == 1
    assert path_copy[0].id != path.project.id


@pytest.mark.django_db
def test_a_project_duplicated_without_its_people_wants_an_account(brand):
    path, w = brand, brand.w
    path.to_the_first_ok()
    url = f"{path.project.atlante}/duplica/"
    body = {"nome": "Atelier Ginestra - Brand estate", "codice": "ATGE", "ruoli": False}
    refused = w.as_(path.renata).post(url, body, format="json")
    assert refused.status_code == 400 and list(refused.data["errors"]) == ["account"]
    new, _, made = w.duplicate_project(path.renata, path.project, **body, account=str(path.tea.id), task=True)
    assert made["identifier"] == "ATGE"
    # Tea is the Account: the open task, in the first phase, is hers. Nobody else was brought along.
    copy = Issue.issue_objects.get(project_id=new.id)
    assert phase_key(new, copy) == "brief" and executors(copy) == {path.tea.id}
    # Somebody who is not of the project it comes from cannot duplicate it.
    assert w.as_(path.nadia).get(url).status_code == 404
    assert isinstance(w, World)
