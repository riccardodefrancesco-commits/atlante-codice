# Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""The Sfera di cristallo and the Board of Il tuo lavoro (compito 03, pezzo 4; regole_sfera.py of zeta3-progetti), on
the example day of the designs: Tuesday 27 October 2026."""

import importlib
import json
from datetime import date

import pytest
from crum import impersonate
from django.apps import apps as django_apps

from plane.atlante import example_day
from plane.atlante.my_work import shown_monday
from plane.atlante.phases import as_on
from plane.atlante.your_work import week_group
from plane.atlante.models import PartDone
from plane.db.models import Issue, IssueActivity, State
from plane.atlante.project_templates import TEMPLATES
from plane.atlante.sfera import can_see, moment_of_phase
from plane.atlante.tests.conftest import logged_in

TUESDAY = date(2026, 10, 27)
BASE = "/api/atlante/workspaces/spazio-prova"


@pytest.fixture
def day(team):
    people = example_day.build(team.ws, TUESDAY)
    with as_on(TUESDAY):
        yield people


def moments(template):
    return {phase.key: moment_of_phase(phase) for phase in TEMPLATES[template].phases}


@pytest.mark.unit
def test_every_phase_finds_its_column():
    video = moments("video")
    assert video["da_pianificare"] == video["script"] == "da_iniziare"
    assert {video[key] for key in ("da_girare", "girato", "montaggio", "grafica_copertina")} == {"in_lavorazione"}
    assert video["revisione_interna"] == "revisione_interna"
    assert video["approvazione_script"] == video["approvazione_cliente"] == "dal_cliente"
    assert video["pubblicazione"] == "da_pubblicare"
    assert video["fatto"] == "fatto" and video["annullato"] is None
    post = moments("post")
    assert (post["struttura"], post["approvazione_struttura"], post["grafica"]) == (
        "da_iniziare",
        "dal_cliente",
        "in_lavorazione",
    )
    assert moments("sito")["analisi"] == "da_iniziare" and moments("sito")["presentazione"] == "dal_cliente"
    assert moments("brand")["brief"] == "da_iniziare"
    # Every phase of every template has its column, or none if cancelled.
    for template in TEMPLATES.values():
        for phase in template.phases:
            assert (moment_of_phase(phase) is None) == (phase.group == "cancelled")


@pytest.mark.unit
@pytest.mark.django_db
def test_only_admins_and_project_managers_see_it(team, day):
    assert can_see(team.ws, day["rick"]) and can_see(team.ws, day["davide"])
    assert not can_see(team.ws, day["virginia"])
    refused = logged_in(day["virginia"]).get(f"{BASE}/sfera/")
    assert refused.status_code == 403
    assert logged_in(day["virginia"]).get(f"{BASE}/sfera/accesso/").json() == {"vede": False}
    assert logged_in(day["davide"]).get(f"{BASE}/sfera/accesso/").json() == {"vede": True}
    assert logged_in(day["virginia"]).get(f"{BASE}/sfera/calendario/?da=2026-10-26&a=2026-10-30").status_code == 403


@pytest.mark.unit
@pytest.mark.django_db
def test_the_board_gives_every_task_its_moment_and_the_card(team, day):
    payload = logged_in(day["davide"]).get(f"{BASE}/sfera/").json()
    by_title = {issue["name"]: issue for issue in payload["issues"]}

    assert by_title["Montaggio intervista chef"]["atlante_moment"] == "in_lavorazione"
    assert by_title["Reel dietro le quinte"]["atlante_moment"] == "revisione_interna"
    assert by_title["Spot panettone"]["atlante_moment"] == "dal_cliente"
    assert by_title["Caroselli ricette"]["atlante_moment"] == "da_iniziare"
    assert by_title["Post apertura palestra"]["atlante_moment"] == "da_pubblicare"
    # The fields of the board card come with it.
    assert by_title["Spot panettone"]["atlante_approval_status"] is not None
    assert payload["admin"] is False and payload["followed_project_ids"]


@pytest.mark.unit
@pytest.mark.django_db
def test_the_board_of_virginia(team, day):
    virginia = day["virginia"]
    payload = logged_in(virginia).get(f"{BASE}/il-tuo-lavoro/{virginia.id}/bacheca/").json()
    parts = {issue["name"]: (issue["atlante_part"], issue["atlante_moment"]) for issue in payload["issues"]}

    # Finished this morning: done, in the column where the task is now.
    assert parts["Montaggio reel ricetta d'autunno"] == ("fatta", "revisione_interna")
    assert parts["Montaggio intervista chef"] == ("adesso", "in_lavorazione")
    assert parts["Script spot di Natale"] == ("arrivo", "da_iniziare")
    # A carousel of a Social project goes to the graphic designer, not to the editor (prova del pezzo 6).
    assert "Caroselli ricette" not in parts
    done = {issue["name"]: issue["atlante_done_on"] for issue in payload["issues"] if issue["atlante_part"] == "fatta"}
    assert done["Montaggio reel ricetta d'autunno"] == "2026-10-27"
    assert len(parts) == len(payload["issues"])


@pytest.mark.unit
@pytest.mark.django_db
def test_plane_filters_also_in_the_sfera(team, day):
    client = logged_in(day["davide"])
    urgent = json.dumps({"priority__in": "urgent"})

    board = client.get(f"{BASE}/sfera/?filters={urgent}").json()["issues"]
    assert board and {issue["priority"] for issue in board} == {"urgent"}
    calendar = client.get(f"{BASE}/sfera/calendario/?da=2026-10-26&a=2026-11-30&date=consegna&filters={urgent}").json()
    assert calendar["entries"] and {entry["priority"] for entry in calendar["entries"]} == {"urgent"}


@pytest.mark.unit
def test_on_saturday_and_sunday_this_week_starts_on_monday():
    sunday, saturday, friday = date(2026, 11, 1), date(2026, 10, 31), date(2026, 10, 30)
    assert shown_monday(sunday) == shown_monday(saturday) == date(2026, 11, 2)
    assert shown_monday(friday) == date(2026, 10, 26)
    # Il tuo lavoro, list: the same week as the Home.
    assert week_group({"due": "2026-11-06"}, sunday) == "settimana"
    assert week_group({"due": "2026-11-13"}, sunday) == "prossima"
    assert week_group({"due": "2026-11-16"}, sunday) == "avanti"


@pytest.mark.unit
@pytest.mark.django_db
def test_closed_by_someone_else_is_not_you_finished(team, day):
    virginia, davide = day["virginia"], day["davide"]
    issue = Issue.objects.get(name="Montaggio intervista chef", workspace=team.ws)
    later = (
        State.objects.filter(project=issue.project, sequence__gt=issue.state.sequence)
        .exclude(group__in=["cancelled", "triage"])
        .order_by("sequence")
        .first()
    )
    with impersonate(davide):
        issue.state = later
        issue.save()

    payload = logged_in(virginia).get(f"{BASE}/il-tuo-lavoro/{virginia.id}/bacheca/").json()
    cards = {card["name"]: card for card in payload["issues"]}
    moved = cards["Montaggio intervista chef"]
    assert moved["atlante_part"] == "fatta" and moved["atlante_done_by"] == (davide.first_name or davide.display_name)
    # Finished by herself this morning: "Hai finito oggi", nobody else.
    assert cards["Montaggio reel ricetta d'autunno"]["atlante_done_by"] is None


@pytest.mark.unit
@pytest.mark.django_db
def test_the_parts_closed_before_take_who_moved_them_from_the_history(team, day):
    virginia, rick = day["virginia"], day["rick"]
    issue = Issue.objects.get(name="Montaggio intervista chef", workspace=team.ws)
    later = (
        State.objects.filter(project=issue.project, sequence__gt=issue.state.sequence)
        .exclude(group__in=["cancelled", "triage"])
        .order_by("sequence")
        .first()
    )
    # Moved on before 1 November: the part did not keep who did it, Plane's history did.
    issue.state = later
    issue.save()
    part = PartDone.objects.get(issue=issue, member=virginia, to_state=later)
    assert part.created_by_id is None
    IssueActivity.objects.create(
        issue=issue, project=issue.project, workspace=team.ws, field="state", new_identifier=later.id, actor=rick
    )

    importlib.import_module("plane.atlante.migrations.0015_chi_ha_spostato_le_parti").who_moved_the_parts(
        django_apps, None
    )

    part.refresh_from_db()
    assert part.created_by_id == rick.id
