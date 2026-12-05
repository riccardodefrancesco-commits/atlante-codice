# Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""End-to-end path of the Onboarding cliente template (giro all'indietro del revisore delle regole, 9 November
2026).

A new invented dental office: welcome and contract, the brand questionnaire, materials and accesses, the kick-off
call of the project manager, the plan of the first month and the client's OK with the explicit yes (phases approved
with the validation of version 1, decision of 26 October, docs/decisioni.md line 76). Rules: docs/decisioni.md;
specifica 08 sections 2 and 9; docs/proposta-notifiche.md; regole_home.py, regole_sfera.py."""

from datetime import date, timedelta

import pytest

from plane.atlante.tests.percorsi import World, check_turn, frozen, phase_key, working

MONDAY = date(2026, 11, 2)
TITLE = "Onboarding Studio Mirto"
CLIENT = "Studio Dentistico Mirto"


@pytest.fixture
def world(team):
    with frozen(MONDAY) as clock:
        yield World(team, clock)


@pytest.mark.django_db
def test_onboarding_from_the_template_to_fatto(world):
    w = world
    ernesto = w.person("ernesto", "Ernesto")  # Account
    fosca = w.person("fosca", "Fosca")  # social media manager
    gilda = w.person("gilda", "Gilda")  # project manager
    nadia = w.person("nadia", "Nadia")
    project = w.project(
        "onboarding",
        "Studio Mirto - Onboarding",
        "STDM",
        ernesto,
        [ernesto, fosca, gilda],
        {"social_media_manager": [fosca], "project_manager": [gilda]},
        w.client(CLIENT, "SDMR", 2),
    )

    def turn(task, phase, people, due, moment, mover=None, told=True):
        return check_turn(w, project, task, phase, people, due, moment, mover, nadia, told)

    assert w.home(gilda)["kind"] == "coordina" and w.sfera(gilda).status_code == 200
    task = w.new_task(ernesto, project, TITLE, priority="medium")
    task = turn(task, "benvenuto", [ernesto], working(MONDAY, 2), "da_iniziare", mover=ernesto)
    w.passa(ernesto, project, task)
    # The questionnaire: the responsible follows it, 15 calendar days for the client.
    task = turn(task, "questionario", [ernesto], MONDAY + timedelta(days=15), "in_lavorazione", ernesto)
    w.passa(ernesto, project, task)
    task = turn(task, "materiali", [ernesto], working(MONDAY, 5), "in_lavorazione", ernesto)
    w.passa(ernesto, project, task)
    task = turn(task, "avvio", [gilda], working(MONDAY, 3), "in_lavorazione")
    w.go(date(2026, 11, 4))
    w.passa(gilda, project, task)
    task = turn(task, "piano", [fosca], working(date(2026, 11, 4), 5), "in_lavorazione")
    w.go(date(2026, 11, 11))
    w.passa(fosca, project, task)
    task = turn(task, "approvazione_cliente", [ernesto], date(2026, 11, 26), "dal_cliente")
    _, box = w.approval(ernesto, project, task, esito="inviata")
    assert box["consent"] is True  # "Ok al piano con il sì esplicito"
    assert w.morning(date(2026, 11, 27))["late"] == 1
    assert w.approval_refused(fosca, project, task, esito="silenzio_assenso") == (
        "Per questo lavoro serve il sì del cliente: niente silenzio-assenso."
    )
    w.approval(fosca, project, task, esito="approvata")
    assert phase_key(project, task) == "fatto"
    lines = [line for _, line in w.history(ernesto, project, task)]
    assert lines[-1] == "ha chiuso la task, da Ok al piano."
    assert ("cliente", f"{CLIENT} ha approvato {TITLE}.") in w.notices(ernesto, task)
    card = [c for c in w.projects_list(ernesto)["progetti"] if c["id"] == str(project.id)][0]
    assert (card["kind"], card["continuous"], card["progress_text"]) == ("Onboarding cliente", False, "1 di 1 fatta")
