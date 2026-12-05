# Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""The list of projects and the logo and symbol of the clients (compito 03, pezzo 6; regole_progetti.py of
zeta3-progetti, "Controlli prima di dire che è finito"), on the example day of the designs: Tuesday 27 October."""

import importlib
import uuid
from datetime import date, timedelta

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile

from plane.atlante import client_images, example_day, example_projects
from plane.atlante.models import Client, ClientImage, PhaseBinding, PlaneCover, ProjectClient, ProjectTemplate
from plane.atlante.phases import as_on, to_whom
from plane.atlante.projects_list import progress_texts, release_text
from plane.atlante.tests.conftest import ADMIN, logged_in, make_issue, make_project
from plane.db.models import Issue, Project, ProjectMember, State, WorkspaceMember

TUESDAY = date(2026, 10, 27)
BASE = "/api/atlante/workspaces/spazio-prova"
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
# What a guest who sees only their own tasks does not get of a project: the numbers of the others.
HIDDEN = ("open", "late", "release", "release_text", "done", "total", "month", "progress_text", "progress_short")
SAFE_SVG = (
    b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><circle cx="12" cy="12" r="9" fill="#A5261D"/></svg>'
)


@pytest.fixture
def day(team):
    people = example_day.build(team.ws, TUESDAY)
    with as_on(TUESDAY):
        yield people


def rows(user):
    payload = logged_in(user).get(f"{BASE}/progetti/")
    assert payload.status_code == 200
    names = dict(Project.objects.values_list("id", "name"))
    return {names[uuid.UUID(row["id"])]: row for row in payload.json()["progetti"]}


def upload(user, client, kind, content, name="logo.png"):
    return logged_in(user).put(
        f"{BASE}/clients/{client.id}/immagini/{kind}/",
        {"file": SimpleUploadedFile(name, content)},
        format="multipart",
    )


@pytest.mark.unit
@pytest.mark.django_db
def test_the_admin_sees_every_project_and_virginia_only_hers(team, day):
    stranger, _ = make_project(team.ws, "ALTR", [(team.admin, ADMIN)])
    seen_by_rick = rows(day["rick"])
    # Rick is admin: also the projects he is not in, each with whether he is in it ("I miei progetti" off).
    assert stranger.name in seen_by_rick and seen_by_rick[stranger.name]["member"] is False
    assert seen_by_rick["Alfa Biscotti · Video"]["member"] is True
    seen_by_virginia = rows(day["virginia"])
    assert stranger.name not in seen_by_virginia
    assert all(row["member"] for row in seen_by_virginia.values())
    # A guest of the workspace in no project: an empty list, not a refusal (prova del pezzo 6).
    assert rows(team.ospite) == {}


@pytest.mark.unit
@pytest.mark.django_db
def test_a_guest_of_the_workspace_sees_their_projects_and_the_marks_of_their_clients(team, day):
    """Prova del pezzo 6: for Fabio, guest of the workspace, the page of the projects waited for ever and the squares
    of the menu were empty."""
    project = Project.objects.get(name="Alfa Biscotti · Video")
    project.guest_view_all_features = False
    project.save()
    ProjectMember.objects.create(project=project, member=team.ospite, role=5, workspace=team.ws)
    example_projects.logos(team.ws)
    alfa = Client.objects.get(workspace=team.ws, name="Alfa Biscotti")
    seen = rows(team.ospite)
    assert set(seen) == {project.name}
    row = seen[project.name]
    # Their project, with the numbers hidden: they see only their own tasks. No number arrives, not even a zero
    # (riprova del pezzo 6: the list showed "0", "0" and "Nessuna").
    assert row["limited"] is True
    assert {key: row[key] for key in HIDDEN} == dict.fromkeys(HIDDEN) | {"progress_text": "", "progress_short": ""}
    assert row["client"]["id"] == str(alfa.id) and set(row["client"]["images"]) == {"logo", "simbolo"}
    # The symbol of the client of their project, for the menu; nothing of the other clients, and nothing to change.
    guest = logged_in(team.ospite)
    assert guest.get(f"{BASE}/clients/{alfa.id}/immagini/simbolo/").status_code == 200
    # Only inside the workspace of the client, also called without Plane's check (security reviewer).
    assert client_images.can_look(team.ws, team.ospite, alfa) is True
    assert client_images.can_look(team.other, team.ospite, alfa) is False
    delta = Client.objects.get(workspace=team.ws, name="Delta Vini")
    assert guest.get(f"{BASE}/clients/{delta.id}/immagini/simbolo/").status_code == 404
    assert upload(team.ospite, alfa, "simbolo", PNG).status_code == 403
    assert guest.delete(f"{BASE}/clients/{alfa.id}/immagini/simbolo/").status_code == 403
    # The list of the clients stays closed to the guests.
    assert guest.get(f"{BASE}/clients/").status_code == 403
    assert guest.get(f"{BASE}/project-clients/").status_code == 403
    # Out of the project: nothing any more.
    ProjectMember.objects.filter(project=project, member=team.ospite).update(is_active=False)
    assert rows(team.ospite) == {}
    assert guest.get(f"{BASE}/clients/{alfa.id}/immagini/simbolo/").status_code == 404


@pytest.mark.unit
@pytest.mark.django_db
def test_a_continuous_project_counts_the_month_and_a_brand_the_whole_project(team, day):
    gamma = Client.objects.get(workspace=team.ws, name="Gamma Palestre")
    example_projects.brand_project(team.ws, TUESDAY)
    seen = rows(day["rick"])
    social = seen["Alfa Biscotti · Social"]
    # The model of the posts: kind Social (prova del pezzo 6), and it counts the month.
    assert social["template"] == "post" and social["kind"] == "Social"
    assert social["continuous"] and social["month"] == "ottobre"
    project = Project.objects.get(name="Alfa Biscotti · Social")
    tasks = Issue.issue_objects.filter(project=project).exclude(state__group="cancelled")
    in_october = tasks.filter(target_date__gte=date(2026, 10, 1), target_date__lt=date(2026, 11, 1))
    assert social["total"] == in_october.count() and tasks.count() >= in_october.count()
    assert social["done"] == in_october.filter(state__group="completed").count()
    assert social["progress_text"] == f"{social['done']} di {social['total']} fatte a ottobre"
    assert social["progress_short"] == f"{social['done']} di {social['total']} a ottobre"
    # A task of November does not count in October.
    states = {state.group: state for state in State.objects.filter(project=project)}
    make_issue(project, states["started"], date(2026, 11, 20))
    assert rows(day["rick"])["Alfa Biscotti · Social"]["total"] == social["total"]
    brand = seen["Gamma Palestre · Brand"]
    assert brand["kind"] == "Brand" and not brand["continuous"] and brand["client"]["id"] == str(gamma.id)
    assert (brand["done"], brand["total"], brand["progress_text"]) == (18, 30, "18 di 30 fatte")
    assert (brand["open"], brand["late"]) == (12, 2)


@pytest.mark.unit
@pytest.mark.django_db
def test_cancelled_tasks_count_in_neither(team, day):
    project = Project.objects.get(name="Gamma Palestre · Video")
    before = rows(day["rick"])["Gamma Palestre · Video"]
    cancelled = State.objects.filter(project=project, group="cancelled").first()
    make_issue(project, cancelled, TUESDAY)
    after = rows(day["rick"])["Gamma Palestre · Video"]
    assert (after["done"], after["total"], after["open"]) == (before["done"], before["total"], before["open"])


@pytest.mark.unit
@pytest.mark.django_db
def test_late_and_next_release_only_when_there_are(team, day):
    seen = rows(day["rick"])
    for row in seen.values():
        if not row["late"]:
            assert row["late"] == 0
        if row["release"] is None:
            assert row["release_text"] is None
    project, states = make_project(team.ws, "VUOT", [(day["rick"], ADMIN)])
    make_issue(project, states["started"], TUESDAY + timedelta(days=3))
    empty = rows(day["rick"])[project.name]
    assert (empty["open"], empty["late"], empty["release"], empty["kind"], empty["client"]) == (1, 0, None, None, None)
    assert empty["progress_text"] == "0 di 1 fatte"
    # One done is singular, the others plural (riprova del pezzo 6).
    assert progress_texts(1, 4, "novembre") == ("1 di 4 fatta a novembre", "1 di 4 a novembre")
    # "ad" before a name that begins with an "a" (test of 10 November): the months, the phases, the people.
    assert progress_texts(2, 4, "aprile") == ("2 di 4 fatte ad aprile", "2 di 4 ad aprile")
    assert to_whom("Alessandra") == "ad Alessandra" and to_whom("Giulia, Anna") == "a Giulia, Anna"
    assert progress_texts(2, 4, None)[0] == "2 di 4 fatte" and progress_texts(0, 1, None)[0] == "0 di 1 fatte"
    # A project without tasks: "Nessuna task", never "0 di 0" (prova del pezzo 6).
    nothing, _ = make_project(team.ws, "NIEN", [(day["rick"], ADMIN)])
    assert rows(day["rick"])[nothing.name]["progress_text"] == "Nessuna task"
    assert rows(day["rick"])[nothing.name]["progress_short"] == "Nessuna task"
    late = make_issue(project, states["started"], TUESDAY - timedelta(days=1))
    assert rows(day["rick"])[project.name]["late"] == 1
    late.state = states["completed"]
    late.save()
    assert rows(day["rick"])[project.name]["late"] == 0


@pytest.mark.unit
def test_the_day_of_the_next_release():
    assert release_text(TUESDAY, TUESDAY) == "oggi"
    assert release_text(date(2026, 10, 29), TUESDAY) == "gio 29"
    assert release_text(date(2026, 11, 2), TUESDAY) == "lun 2"
    assert release_text(date(2026, 11, 12), TUESDAY) == "gio 12 nov"


@pytest.mark.unit
@pytest.mark.django_db
def test_the_account_and_who_works_on_it(team, day):
    row = rows(day["rick"])["Alfa Biscotti · Video"]
    assert row["account"] == str(day["alessandra"].id)
    assert str(day["alessandra"].id) not in row["people"]
    assert str(day["virginia"].id) in row["people"]
    order = {
        str(day[handle].id): day[handle].first_name
        for handle in ("davide", "elena", "giulia", "marco", "rick", "virginia")
    }
    assert [order[member] for member in row["people"]] == sorted(order[member] for member in row["people"])
    # Who has been taken out of the project is not among the faces.
    project = Project.objects.get(name="Alfa Biscotti · Video")
    ProjectMember.objects.filter(project=project, member=day["virginia"]).update(is_active=False)
    assert str(day["virginia"].id) not in rows(day["rick"])["Alfa Biscotti · Video"]["people"]


@pytest.mark.unit
@pytest.mark.django_db
def test_plane_photos_at_random_are_not_a_chosen_image(team, day):
    project = Project.objects.get(name="Delta Vini · Video")
    assert rows(day["rick"])[project.name]["chosen_image"] is False
    project.cover_image = "https://images.example.com/stock-1.jpg"
    project.save()
    PlaneCover.objects.create(project=project, cover_image=project.cover_image)
    assert rows(day["rick"])[project.name]["chosen_image"] is False
    # Somebody chooses another one: now it shows.
    project.cover_image = "https://images.example.com/chosen.jpg"
    project.save()
    assert rows(day["rick"])[project.name]["chosen_image"] is True


@pytest.mark.unit
@pytest.mark.django_db
def test_the_migration_marks_the_photos_of_today(team, day):
    project = Project.objects.get(name="Beta Moda · Social")
    project.cover_image = "https://images.example.com/stock-2.jpg"
    project.save()
    migration = importlib.import_module("plane.atlante.migrations.0019_logo_del_cliente")
    from django.apps import apps as django_apps

    migration.mark_plane_covers(django_apps, None)
    migration.mark_plane_covers(django_apps, None)  # twice: nothing new
    assert PlaneCover.objects.filter(project=project).count() == 1
    assert not PlaneCover.objects.filter(project__name="Alfa Biscotti · Video").exists()
    assert rows(day["rick"])[project.name]["chosen_image"] is False


@pytest.mark.unit
@pytest.mark.django_db
def test_the_client_sheet_shows_the_same_progress(team, day):
    alfa = Client.objects.get(workspace=team.ws, name="Alfa Biscotti")
    sheet = logged_in(day["rick"]).get(f"{BASE}/clients/{alfa.id}/projects/").json()
    listed = rows(day["rick"])
    for project in sheet:
        row = listed[project["name"]]
        assert (project["done"], project["total"], project["progress_text"]) == (
            row["done"],
            row["total"],
            row["progress_text"],
        )


@pytest.mark.unit
@pytest.mark.django_db
def test_admin_project_manager_and_the_account_of_the_client_load_the_logo(team, day):
    alfa = Client.objects.get(workspace=team.ws, name="Alfa Biscotti")
    alfa.internal_contact = day["alessandra"]
    alfa.save()
    assert upload(day["rick"], alfa, "logo", PNG).status_code == 200
    assert upload(day["davide"], alfa, "simbolo", PNG).status_code == 200  # project manager
    assert upload(day["alessandra"], alfa, "logo", SAFE_SVG, "logo.svg").status_code == 200  # the client's Account
    refused = upload(day["virginia"], alfa, "logo", PNG)
    assert refused.status_code == 403 and "referente interno del cliente" in refused.json()["error"]
    assert upload(team.ospite, alfa, "logo", PNG).status_code == 403
    # Never deleted: the two logos before are put aside.
    assert ClientImage.objects.filter(client=alfa, kind="logo").count() == 2
    assert ClientImage.objects.filter(client=alfa, kind="logo", removed_at__isnull=True).count() == 1
    shown = logged_in(day["virginia"]).get(f"{BASE}/clients/{alfa.id}/immagini/logo/")
    assert shown.status_code == 200 and shown["Content-Type"] == "image/svg+xml" and shown.content == SAFE_SVG
    assert "sandbox" in shown["Content-Security-Policy"] and shown["X-Content-Type-Options"] == "nosniff"
    # The clients carry the versions, so the address changes with a new image.
    listed = logged_in(day["virginia"]).get(f"{BASE}/clients/").json()
    images = next(client for client in listed if client["id"] == str(alfa.id))["images"]
    assert set(images) == {"logo", "simbolo"}


@pytest.mark.unit
@pytest.mark.django_db
def test_togli_puts_the_image_aside(team, day):
    beta = Client.objects.get(workspace=team.ws, name="Beta Moda")
    upload(day["rick"], beta, "simbolo", PNG)
    assert logged_in(day["virginia"]).delete(f"{BASE}/clients/{beta.id}/immagini/simbolo/").status_code == 403
    answer = logged_in(day["rick"]).delete(f"{BASE}/clients/{beta.id}/immagini/simbolo/")
    assert answer.status_code == 200 and answer.json() == {"immagini": {}}
    assert ClientImage.objects.filter(client=beta, kind="simbolo").count() == 1  # still there, put aside
    assert logged_in(day["rick"]).get(f"{BASE}/clients/{beta.id}/immagini/simbolo/").status_code == 404


@pytest.mark.unit
@pytest.mark.django_db
@pytest.mark.parametrize(
    "content",
    [
        b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>',
        b'<svg xmlns="http://www.w3.org/2000/svg" onload="alert(1)"><rect/></svg>',
        b'<svg xmlns="http://www.w3.org/2000/svg"><a href="javascript:alert(1)"><rect/></a></svg>',
        b'<svg xmlns="http://www.w3.org/2000/svg" xmlns:x="http://www.w3.org/1999/xlink"><image x:href="https://altrove.example/a.png"/></svg>',
        b'<svg xmlns="http://www.w3.org/2000/svg"><foreignObject><div/></foreignObject></svg>',
        b'<?xml version="1.0"?><!DOCTYPE svg [<!ENTITY a "aaaa">]><svg xmlns="http://www.w3.org/2000/svg">&a;</svg>',
        b'<svg xmlns="http://www.w3.org/2000/svg"><style>@import url(https://altrove.example/a.css);</style></svg>',
        b'<svg xmlns="http://www.w3.org/2000/svg"><rect style="fill:url(https://altrove.example/#a)"/></svg>',
        # After the security reviewer of piece 6: processing instructions, XSLT, other namespaces, animations that
        # change a link, javascript: hidden with a tab, url() with quotes or without the scheme.
        b'<?xml version="1.0"?><?xml-stylesheet type="text/xsl" href=""?><svg xmlns="http://www.w3.org/2000/svg"/>',
        b'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xsl="http://www.w3.org/1999/XSL/Transform" '
        b'xsl:version="1.0"><xsl:element name="script"/></svg>',
        b'<svg xmlns="http://www.w3.org/2000/svg" xmlns:h="http://www.w3.org/1999/xhtml"><h:div/></svg>',
        b'<svg xmlns="http://www.w3.org/2000/svg"><a><set attributeName="href" to="#x"/><rect/></a></svg>',
        b'<svg xmlns="http://www.w3.org/2000/svg"><rect fill="java&#9;script:alert(1)"/></svg>',
        b'<svg xmlns="http://www.w3.org/2000/svg"><rect style="fill:url(\'https://altrove.example/a\')"/></svg>',
        b'<svg xmlns="http://www.w3.org/2000/svg"><rect style="fill:url(//altrove.example/a)"/></svg>',
    ],
)
def test_an_svg_with_code_or_links_outside_is_refused(team, day, content):
    alfa = Client.objects.get(workspace=team.ws, name="Alfa Biscotti")
    answer = upload(day["rick"], alfa, "logo", content, "logo.svg")
    assert answer.status_code == 400 and answer.json()["error"] == client_images.UNSAFE_SVG
    assert not ClientImage.objects.filter(client=alfa).exists()


@pytest.mark.unit
@pytest.mark.django_db
def test_only_images_up_to_one_mega(team, day):
    alfa = Client.objects.get(workspace=team.ws, name="Alfa Biscotti")
    assert (
        upload(day["rick"], alfa, "logo", b"%PDF-1.7 non un'immagine", "logo.pdf").json()["error"]
        == client_images.WRONG_TYPE
    )
    too_big = upload(day["rick"], alfa, "logo", PNG + b"\x00" * client_images.MAX_BYTES)
    assert too_big.status_code == 400 and too_big.json()["error"] == client_images.TOO_BIG
    assert upload(day["rick"], alfa, "copertina", PNG).status_code == 400
    assert not ClientImage.objects.filter(client=alfa).exists()


@pytest.mark.unit
@pytest.mark.django_db
def test_the_images_stay_in_their_workspace(team, day):
    alfa = Client.objects.get(workspace=team.ws, name="Alfa Biscotti")
    upload(day["rick"], alfa, "logo", PNG)
    other = f"/api/atlante/workspaces/altro-spazio/clients/{alfa.id}/immagini/logo/"
    assert logged_in(team.estraneo).get(other).status_code == 404
    assert logged_in(team.estraneo).get(f"{BASE}/clients/{alfa.id}/immagini/logo/").status_code == 403
    assert upload(team.estraneo, alfa, "logo", PNG).status_code == 403


@pytest.mark.unit
@pytest.mark.django_db
def test_the_example_of_the_designs(team, day):
    given = example_projects.logos(team.ws)
    assert set(given) == {"Alfa Biscotti", "Delta Vini", "Gamma Palestre"}
    assert example_projects.logos(team.ws) == []  # once
    beta = Client.objects.get(workspace=team.ws, name="Beta Moda")
    assert not ClientImage.objects.filter(client=beta).exists()
    for image in ClientImage.objects.all():
        assert client_images.svg_is_safe(bytes(image.content))
    assert example_projects.brand_project(team.ws, TUESDAY) == 30
    assert example_projects.brand_project(team.ws, TUESDAY) == 0
    brand = Project.objects.get(name="Gamma Palestre · Brand")
    assert ProjectTemplate.objects.get(project=brand).template == "brand"
    assert ProjectClient.objects.get(project=brand).client.name == "Gamma Palestre"
    assert WorkspaceMember.objects.filter(workspace=team.ws, member=day["alessandra"]).exists()
    assert example_projects.archived_project(team.ws, TUESDAY) == 4
    archived = rows(day["rick"])["Beta Moda · Sfilata 2025"]
    assert (archived["done"], archived["total"], archived["open"]) == (4, 4, 0)
    assert Project.objects.get(name="Beta Moda · Sfilata 2025").archived_at is not None


@pytest.mark.unit
def test_a_drawing_with_its_own_gradient_is_fine():
    drawing = (
        b'<?xml version="1.0" encoding="UTF-8"?><svg xmlns="http://www.w3.org/2000/svg" '
        b'xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="0 0 24 24"><defs><linearGradient id="g">'
        b'<stop offset="0" stop-color="#A5261D"/></linearGradient></defs><rect fill="url(#g)" width="24" height="24"/>'
        b'<use xlink:href="#g"/><style>rect { fill: url("#g"); }</style></svg>'
    )
    assert client_images.svg_is_safe(drawing)


@pytest.mark.unit
@pytest.mark.django_db
def test_too_many_images_in_an_hour_are_refused(team, day, monkeypatch):
    monkeypatch.setattr(client_images, "UPLOADS_PER_HOUR", 2)
    alfa = Client.objects.get(workspace=team.ws, name="Alfa Biscotti")
    assert upload(day["rick"], alfa, "logo", PNG).status_code == 200
    assert upload(day["rick"], alfa, "simbolo", PNG).status_code == 200
    refused = upload(day["rick"], alfa, "logo", PNG)
    assert refused.status_code == 429 and refused.json()["error"] == client_images.TOO_MANY
    assert ClientImage.objects.filter(client=alfa).count() == 2
    # Every new image has a new version, also in the same second.
    images = ClientImage.objects.filter(client=alfa)
    assert len({image.id.hex[:12] for image in images}) == 2


@pytest.mark.unit
@pytest.mark.django_db
def test_the_client_sheet_still_shows_every_project_of_the_client(team, day):
    """Who sees which projects of a client comes with the permissions of release 0.6: until then the team sees every
    project of the client in its sheet, as since piece 1, while the list of projects shows only the person's."""
    alfa = Client.objects.get(workspace=team.ws, name="Alfa Biscotti")
    other, _ = make_project(team.ws, "ALFX", [(day["rick"], ADMIN)])
    ProjectClient.objects.create(project=other, client=alfa, workspace=team.ws)
    by_virginia = {
        project["name"] for project in logged_in(day["virginia"]).get(f"{BASE}/clients/{alfa.id}/projects/").json()
    }
    assert other.name in by_virginia and "Alfa Biscotti · Video" in by_virginia
    assert other.name not in rows(day["virginia"])


@pytest.mark.unit
@pytest.mark.django_db
def test_a_guest_of_a_project_gets_no_numbers_of_the_others(team, day):
    project = Project.objects.get(name="Alfa Biscotti · Video")
    project.guest_view_all_features = False
    project.save()
    ProjectMember.objects.filter(project=project, member=day["virginia"]).update(role=5)
    row = rows(day["virginia"])[project.name]
    assert row["limited"] is True
    assert {key: row[key] for key in HIDDEN} == dict.fromkeys(HIDDEN) | {"progress_text": "", "progress_short": ""}
    rick = rows(day["rick"])[project.name]
    assert rick["limited"] is False and rick["open"] > 0
    alfa = Client.objects.get(workspace=team.ws, name="Alfa Biscotti")
    sheet = {p["name"]: p for p in logged_in(day["virginia"]).get(f"{BASE}/clients/{alfa.id}/projects/").json()}
    # The same in the client sheet, tab Progetti: an empty row, not "0 aperte" (riprova del pezzo 6).
    assert sheet[project.name]["limited"] is True
    numbers = ("total_issues", "completed_issues", "open_issues", "overdue_issues", "done", "total")
    assert [sheet[project.name][key] for key in numbers] == [None] * len(numbers)
    assert sheet[project.name]["progress_text"] == ""
    by_rick = {p["name"]: p for p in logged_in(day["rick"]).get(f"{BASE}/clients/{alfa.id}/projects/").json()}
    assert by_rick[project.name]["limited"] is False and by_rick[project.name]["open_issues"] == rick["open"]


@pytest.mark.unit
@pytest.mark.django_db
def test_the_social_projects_of_before_get_the_model_of_the_posts(team, monkeypatch):
    """Prova del pezzo 6: on the Mac "Alfa Biscotti · Social" and "Beta Moda · Social" had the model Video, as the
    example day made them before. --elenco-progetti gives them the model of the posts, with their tasks."""
    monkeypatch.setattr(example_day, "SOCIAL", frozenset())
    people = example_day.build(team.ws, TUESDAY)
    monkeypatch.undo()
    project = Project.objects.get(name="Alfa Biscotti · Social")
    assert ProjectTemplate.objects.get(project=project).template == "video"
    count = Issue.issue_objects.filter(project=project).count()
    executors = {issue.name: set(issue.assignees.values_list("id", flat=True)) for issue in project.project_issue.all()}
    with as_on(TUESDAY):
        assert example_projects.social_models(team.ws) == ["Alfa Biscotti · Social", "Beta Moda · Social"]
        assert example_projects.social_models(team.ws) == []
    assert ProjectTemplate.objects.get(project=project).template == "post"
    phases = {binding.state_id: binding.phase for binding in PhaseBinding.objects.filter(project=project)}
    by_title = {issue.name: phases.get(issue.state_id) for issue in Issue.issue_objects.filter(project=project)}
    assert len(by_title) == count and all(by_title.values())
    assert by_title["Montaggio stories evento"] == "grafica"
    assert by_title["Grafiche evento autunno"] == "grafica"
    assert by_title["Caroselli ricette"] == "struttura"
    # The same people on the same tasks; no column of the videos left.
    assert executors == {
        issue.name: set(issue.assignees.values_list("id", flat=True)) for issue in project.project_issue.all()
    }
    names = set(State.objects.filter(project=project).values_list("name", flat=True))
    assert not names & {"Da girare", "Girato", "In montaggio", "Copertina in grafica"}
    assert rows(people["rick"])["Alfa Biscotti · Social"]["kind"] == "Social"
