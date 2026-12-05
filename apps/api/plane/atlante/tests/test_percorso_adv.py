# Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""End-to-end path of the ADV online template (giro all'indietro del revisore delle regole, 9 November 2026).

A campaign of an invented hardware store: the strategy and budget with the explicit yes (no silent consent), the
creatives approved by silent consent confirmed by a person (they are content), the campaign until the date of
publication, Fatto. Rules: specifica 08 sections 2, 8 and 9; docs/decisioni.md (20 and 22 October);
docs/proposta-notifiche.md; regole_sfera.py."""

from datetime import date

import pytest

from plane.atlante.tests.percorsi import World, check_turn, frozen, phase_key, working

MONDAY = date(2026, 11, 2)
PUBLICATION = date(2026, 12, 21)
TITLE = "Campagna Natale ferramenta"
CLIENT = "Ferramenta Quercia"


@pytest.fixture
def world(team):
    with frozen(MONDAY) as clock:
        yield World(team, clock)


@pytest.mark.django_db
def test_adv_from_the_template_to_fatto(world):
    w = world
    agata = w.person("agata", "Agata")  # Account
    brenno = w.person("brenno", "Brenno")  # social media manager and reviewer
    celeste = w.person("celeste", "Celeste")  # graphic designer
    nadia = w.person("nadia", "Nadia")
    project = w.project(
        "adv",
        "Ferramenta Quercia - ADV",
        "FRQA",
        agata,
        [agata, brenno, celeste],
        {"social_media_manager": [brenno], "grafico": [celeste], "revisore_interno": [brenno]},
        w.client(CLIENT, "FRQC", 2),
    )

    def turn(task, phase, people, due, moment, mover=None, told=True):
        return check_turn(w, project, task, phase, people, due, moment, mover, nadia, told)

    task = w.new_task(agata, project, TITLE, priority="medium")
    w.choices(agata, project, task, pubblicazione=PUBLICATION.isoformat())
    task = turn(task, "informazioni", [agata], working(MONDAY, 3), "da_iniziare", mover=agata)
    w.passa(agata, project, task)
    task = turn(task, "strategia", [brenno], working(MONDAY, 5), "in_lavorazione")
    w.passa(brenno, project, task)
    task = turn(task, "ok_strategia", [agata], date(2026, 11, 17), "dal_cliente")
    _, box = w.approval(agata, project, task, esito="inviata")
    assert box["consent"] is True
    # The strategy needs the yes: no silent consent after 15 days.
    assert w.morning(date(2026, 11, 18))["late"] == 1
    assert w.approval_refused(brenno, project, task, esito="silenzio_assenso") == (
        "Per questo lavoro serve il sì del cliente: niente silenzio-assenso."
    )
    w.approval(brenno, project, task, esito="approvata")
    task = turn(task, "creativita", [celeste], working(date(2026, 11, 18), 7), "in_lavorazione")
    w.passa(celeste, project, task)
    task = turn(task, "revisione_interna", [celeste], working(date(2026, 11, 18), 2), "revisione_interna", celeste)
    assert w.reviews(brenno, project, task)["reference"] == "immagine"
    w.look_and_fix(project, task, [brenno], celeste)
    w.passa(celeste, project, task)
    task = turn(task, "approvazione_cliente", [agata], date(2026, 12, 3), "dal_cliente")
    _, box = w.approval(agata, project, task, esito="inviata")
    assert box["consent"] is False  # the creatives are content: silent consent
    assert w.morning(date(2026, 12, 4))["to_confirm"] == 1
    w.approval(brenno, project, task, esito="silenzio_assenso")
    task = turn(task, "campagna", [brenno], PUBLICATION, "in_lavorazione", mover=brenno)
    w.go(PUBLICATION)
    task, sheet = w.passa(brenno, project, task)
    assert phase_key(project, task) == "fatto" and sheet["closing"]["in_order"] is True
    lines = [line for _, line in w.history(agata, project, task)]
    assert lines[-1] == "ha chiuso la task, da Campagna attiva."
    card = [c for c in w.projects_list(agata)["progetti"] if c["id"] == str(project.id)][0]
    assert (card["kind"], card["continuous"], card["done"], card["total"]) == ("ADV", True, 1, 1)
