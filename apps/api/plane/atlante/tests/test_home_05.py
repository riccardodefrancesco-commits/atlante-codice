# Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""The checks of the Home and of Il tuo lavoro (compito 03, pezzo 2; regole_home.py, "Controlli prima di dire
che è finito"), on the example day of the designs: Tuesday 27 October 2026."""

from datetime import date

import pytest

from plane.atlante import example_day, reviews, task_sheet
from plane.atlante.home import assign_menu, bucket_labels, home_payload, week_cell
from plane.atlante.models import ProjectRole, TaskRole
from plane.atlante.my_work import week_days
from plane.atlante.phases import as_on
from plane.atlante.your_work import your_work_payload
from plane.atlante.tests.conftest import MEMBER, make_user
from plane.db.models import Issue, Project, ProjectMember, WorkspaceMember

TUESDAY = date(2026, 10, 27)


@pytest.fixture
def day(team):
    people = example_day.build(team.ws, TUESDAY)
    with as_on(TUESDAY):
        yield people


def text(pieces):
    return "".join(piece for piece, _ in pieces)


def home(team, person):
    return home_payload(team.ws, person, TUESDAY)


def task(title):
    return Issue.issue_objects.get(name=title)


@pytest.mark.unit
@pytest.mark.django_db
def test_virginia_her_sentence_and_her_week(team, day):
    payload = home(team, day["virginia"])

    assert payload["kind"] == "esegue"
    assert text(payload["sentence"]) == "Oggi hai 2 consegne, più 1 in ritardo da ieri. Domani ne hai una urgente."
    assert [piece for piece in payload["sentence"] if piece[1] == "r"] == [("1 in ritardo da ieri", "r")]
    week = payload["week"]["days"]
    assert [[task["title"] for task in cell["tasks"]] for cell in week] == [
        ["Montaggio intervista chef"],
        ["Montaggio reel listino", "Montaggio stories evento"],
        ["Reel tutorial ricetta"],
        [],
        ["Reel dietro le quinte", "Video backstage sfilata"],
    ]
    assert week[0]["tasks"][0]["late"] and week[0]["past"]
    assert week[1]["today"] and not any(cell["today"] for cell in week if cell is not week[1])
    assert payload["week"]["next"] == {"deliveries": 2, "days_text": "lunedì 2 e martedì 3"}


@pytest.mark.unit
@pytest.mark.django_db
def test_virginia_her_list_by_day(team, day):
    payload = home(team, day["virginia"])
    groups = {}
    for row in payload["mine"]:
        groups.setdefault(row["bucket"], []).append(row["title"])

    assert groups == {
        "ritardo": ["Montaggio intervista chef"],
        "oggi": ["Montaggio reel listino", "Montaggio stories evento"],
        "domani": ["Reel tutorial ricetta"],
        "settimana": ["Reel dietro le quinte", "Video backstage sfilata"],
    }
    assert payload["buckets"]["oggi"] == "Oggi · martedì 27"
    assert payload["buckets"]["domani"] == "Domani · mercoledì 28"
    assert payload["buckets"]["settimana"] == "Entro venerdì 30"
    notes = {row["title"]: row["note"] for row in payload["mine"]}
    assert notes["Montaggio intervista chef"] == "correzioni del cliente, giro 2"
    assert [row["title"] for row in payload["done_today"]] == ["Montaggio reel ricetta d'autunno"]


@pytest.mark.unit
def test_on_friday_the_next_group_is_monday_and_the_holiday_is_a_holiday():
    assert bucket_labels(date(2026, 10, 30))["domani"] == "Lunedì 2"
    week = [week_cell(day, date(2026, 12, 7)) for day in week_days(date(2026, 12, 7))]
    assert [cell["holiday"] for cell in week] == [False, True, False, False, False]


@pytest.mark.unit
@pytest.mark.django_db
def test_the_reviewer_has_to_look_before_who_corrects(team, day):
    rows = {row["title"]: row for row in home(team, day["virginia"])["mine"]}
    behind = rows["Reel dietro le quinte"]
    assert behind["note"] == "correggi dopo che Rick ha guardato"
    assert behind["pass"]["enabled"] is False

    rick = {row["title"]: row for row in home(team, day["rick"])["mine"]}
    assert rick["Reel dietro le quinte"]["part"] == "guardare"
    assert rick["Reel dietro le quinte"]["note"] == "da guardare"

    issue = task("Reel dietro le quinte")
    reviews.mark_seen(issue, reviews.open_review(issue), day["rick"])
    assert "Reel dietro le quinte" not in {row["title"] for row in home(team, day["rick"])["mine"]}


@pytest.mark.unit
@pytest.mark.django_db
def test_the_shooting_day_is_full_for_who_shoots(team, day):
    people = {person["name"]: person for person in home(team, day["davide"])["chi_libero"]["people"]}
    tuesday = people["Marco"]["boxes"][1]
    assert tuesday["shooting"] == "Riprese palestra centro"
    assert tuesday["full"]


@pytest.mark.unit
@pytest.mark.django_db
def test_ho_finito_moves_the_task_on_and_it_is_done_today(team, day):
    issue = task("Montaggio reel listino")
    task_sheet.pass_on(issue, day["virginia"])

    payload = home(team, day["virginia"])
    assert "Montaggio reel listino" not in {row["title"] for row in payload["mine"]}
    assert payload["done_today"][0]["title"] == "Montaggio reel listino"
    assert payload["done_today"][0]["phase"]["name"] == "Revisione interna"


@pytest.mark.unit
@pytest.mark.django_db
def test_who_is_free_this_week(team, day):
    panel = home(team, day["davide"])["chi_libero"]
    people = {person["name"]: person for person in panel["people"]}
    assert [box["count"] for box in people["Elena"]["boxes"]] == [0, 2, 3, 1, 1]
    assert people["Elena"]["boxes"][2]["full"]
    weeks = [person["week"] for person in panel["people"]]
    assert weeks == sorted(weeks)
    assert people["Marco"]["work"].startswith("riprese")


@pytest.mark.unit
@pytest.mark.django_db
def test_assign_proposes_the_freest_first(team, day):
    menu = assign_menu(task("Montaggio reel vendemmia"), day["davide"], TUESDAY)

    assert menu["due_text"] == "Prioritario (3 gg): se la assegni oggi, la consegna è venerdì 30"
    candidates = [(person["name"], person["total"]) for person in menu["candidates"]]
    assert candidates == [("Marco", 2), ("Virginia", 5), ("Elena", 7)]
    assert menu["candidates"][2]["detail"] == "7 consegne fino a venerdì · giorno pieno: mercoledì"
    assert menu["candidates"][2]["full"]


@pytest.mark.unit
@pytest.mark.django_db
def test_every_person_sees_the_panels_of_their_role(team, day):
    virginia, alessandra, davide = (home(team, day[name]) for name in ("virginia", "alessandra", "davide"))

    assert virginia["panels"] == ["ti_chiedono", "tuoi_progetti"]
    assert alessandra["kind"] == "segue" and alessandra["panels"] == ["da_assegnare", "approvazioni", "stato_progetti"]
    assert davide["kind"] == "coordina" and "chi_libero" in davide["panels"]
    # "Spot panettone" was sent 16 days ago: its delivery, the client's last day, was yesterday.
    assert text(alessandra["sentence"]) == "Oggi hai 2 task e 1 approvazione da confermare. 2 task sono in ritardo."
    assert text(davide["sentence"]).endswith("4 task sono in ritardo e 1 non ha ancora nessuno.")
    assert [row["title"] for row in alessandra["approvazioni"]] == [
        "Spot panettone",
        "Reel listino autunno",
        "Presentazione nuovo sito",
    ]


@pytest.mark.unit
@pytest.mark.django_db
def test_virginia_is_asked_three_things(team, day):
    panel = home(team, day["virginia"])["ti_chiedono"]

    assert panel["count"] == 3
    assert [text(row["text"]) for row in panel["rows"]] == [
        "Elena ti ha scritto in Montaggio stories evento: «I file nuovi sono in Materiali»",
        "Alessandra ti ha assegnato Video backstage sfilata.",
        "Alfa Biscotti ha chiesto modifiche su Montaggio intervista chef: 3 correzioni.",
    ]
    assert [row["when"] for row in panel["rows"]] == ["oggi alle 9:12", "ieri alle 17:40", "ieri alle 16:02"]


@pytest.mark.unit
@pytest.mark.django_db
def test_your_work_has_every_task_where_virginia_has_a_part(team, day):
    payload = your_work_payload(team.ws, day["virginia"], day["virginia"], TUESDAY)
    groups = {}
    for row in payload["rows"]:
        groups.setdefault(row["group"], set()).add(row["title"])

    assert {"Sottotitoli in inglese", "Reel apertura palestra"} <= groups["prossima"]
    coming = {row["title"] for row in payload["rows"] if row["part"] == "arrivo"}
    assert "Script spot di Natale" in coming
    # The carousels of a Social project go to the graphic designer, not to the editor (prova del pezzo 6).
    assert "Caroselli ricette" not in coming
    assert payload["done"]["label"] == "Fatte a ottobre"
    assert payload["done"]["count"] == 5
    assert (payload["done"]["previous_label"], payload["done"]["previous_count"]) == ("a settembre", 2)


@pytest.mark.unit
def test_two_projects_that_would_read_the_same_show_their_real_names():
    from plane.atlante.home import projects_panel

    beta = {"id": "beta", "code": "BTMD", "name": "Beta Moda", "color": "#8e4ec6"}
    rows = [
        {
            "part": "adesso",
            "project_id": "p1",
            "project_name": "Social",
            "project_full_name": "Beta Moda · Social",
            "client": beta,
        },
        {
            "part": "adesso",
            "project_id": "p2",
            "project_name": "Social",
            "project_full_name": "Beta Moda: social",
            "client": beta,
        },
        {
            "part": "adesso",
            "project_id": "p3",
            "project_name": "Video",
            "project_full_name": "Beta Moda · Video",
            "client": beta,
        },
    ]
    # p4 has no client: one of its tasks has Gamma Palestre, the project keeps its name (Rick's test of the pezzo 5).
    gamma = {"id": "gamma", "code": "GMPL", "name": "Gamma Palestre", "color": "#30a46c"}
    rows.append(
        {
            "part": "adesso",
            "project_id": "p4",
            "project_name": "Produzione video (prova)",
            "project_full_name": "Produzione video (prova)",
            "client": gamma,
        }
    )
    panel = {entry["project_id"]: entry for entry in projects_panel(rows, own={"p1": beta, "p2": beta, "p3": beta})}

    assert (panel["p1"]["full_name"], panel["p2"]["full_name"]) == ("Beta Moda · Social", "Beta Moda: social")
    assert panel["p3"]["full_name"] is None  # only one Video: "Beta Moda · Video" as before
    assert (panel["p3"]["name"], panel["p3"]["client"]) == ("Video", beta)
    assert (panel["p4"]["name"], panel["p4"]["client"]) == ("Produzione video (prova)", None)


@pytest.mark.unit
@pytest.mark.django_db
def test_who_coordinates_sees_the_projects_without_an_account(team, day):
    """Design system, table 14, "Responsabile mancante"; Rick, 10 November (second round): a small box in the Home of
    who coordinates with the projects without an Account, one row for each project with how many open tasks nobody
    follows. Empty, it is not there; who executes or follows never has it."""
    davide, virginia, alessandra = (home(team, day[name]) for name in ("davide", "virginia", "alessandra"))
    assert davide["progetti_senza_account"] == {"count": 0, "rows": []}
    assert virginia["progetti_senza_account"] is None and alessandra["progetti_senza_account"] is None

    # A project loses its Account: its open tasks have nobody who follows them, the closed ones do not count.
    orphan = task("Montaggio reel vendemmia")
    ProjectRole.objects.filter(project=orphan.project, role="account").delete()
    open_ones = Issue.issue_objects.filter(project=orphan.project).exclude(
        state__group__in=("completed", "cancelled")
    )
    panel = home(team, day["davide"])["progetti_senza_account"]
    assert panel["count"] == 1 and open_ones.count() > 1
    (row,) = panel["rows"]
    assert (row["project_id"], row["name"], row["tasks"]) == (
        str(orphan.project_id),
        orphan.project.name,
        open_ones.count(),
    )
    assert home(team, day["virginia"])["progetti_senza_account"] is None

    # A responsible person chosen on the task is enough for that task; chosen on all, the project leaves the box.
    TaskRole.objects.create(issue=orphan, role="responsabile", member=day["alessandra"])
    assert home(team, day["davide"])["progetti_senza_account"]["rows"][0]["tasks"] == open_ones.count() - 1
    for issue in open_ones.exclude(pk=orphan.pk):
        TaskRole.objects.create(issue=issue, role="responsabile", member=day["alessandra"])
    assert home(team, day["davide"])["progetti_senza_account"] == {"count": 0, "rows": []}


@pytest.mark.unit
@pytest.mark.django_db
def test_the_projects_without_an_account_with_the_most_tasks_come_first(team, day):
    orphans = []
    for project in Project.objects.filter(workspace=team.ws).order_by("name"):
        ProjectRole.objects.filter(project=project, role="account").delete()
        count = Issue.issue_objects.filter(project=project).exclude(state__group__in=("completed", "cancelled")).count()
        if count:
            orphans.append((-count, project.name.lower(), str(project.id)))
    panel = home(team, day["davide"])["progetti_senza_account"]
    assert len(orphans) > 1 and panel["count"] == len(orphans)
    assert [row["project_id"] for row in panel["rows"]] == [project_id for _, _, project_id in sorted(orphans)]


@pytest.mark.unit
@pytest.mark.django_db
def test_a_project_manager_sees_only_the_projects_without_an_account_they_can_see(team, day):
    """Security reviewer, 10 November: who coordinates sees in the box only what they can already see. A project
    manager of one project gets nothing, not even the number, about another project that has no Account."""
    orphan = task("Montaggio reel vendemmia")
    ProjectRole.objects.filter(project=orphan.project, role="account").delete()
    assert home(team, day["davide"])["progetti_senza_account"]["count"] == 1
    paola = make_user("paola")
    WorkspaceMember.objects.create(workspace=team.ws, member=paola, role=MEMBER)
    hers = Project.objects.filter(workspace=team.ws).exclude(pk=orphan.project_id).first()
    ProjectMember.objects.create(project=hers, member=paola, role=MEMBER, workspace=team.ws)
    ProjectRole.objects.create(project=hers, role="project_manager", member=paola)

    payload = home(team, paola)

    assert payload["kind"] == "coordina"
    assert payload["progetti_senza_account"] == {"count": 0, "rows": []}
