# Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""End-to-end path of the Grafica singola template (giro all'indietro del revisore delle regole, 9 November 2026).

A poster of an invented brewery: the information, the artistic direction approved by silent consent confirmed by a
person (article 9.1, decision of 22 October), a card dragged on Fatto by mistake with phases skipped and "Annulla"
that puts everything back (pezzo 7, scelta 3 and the changes of 6 November), the review, the client, the print,
Fatto. Rules: specifica 08 sections 2, 8 and 9; docs/decisioni.md; docs/proposta-chiudere-e-duplicare.md;
regole_home.py, regole_sfera.py."""

from datetime import date

import pytest

from plane.atlante.tests.percorsi import World, check_turn, frozen, home_rows, row, working

MONDAY = date(2026, 11, 2)
TITLE = "Locandina festa della birra"
CLIENT = "Birrificio Pinolo"


class GraphicPath:
    def __init__(self, team, clock):
        self.w = w = World(team, clock)
        self.elio = w.person("elio", "Elio")  # Account
        self.greta = w.person("greta", "Greta")  # graphic designer
        self.ivo = w.person("ivo", "Ivo")  # reviewer
        self.marisa = w.person("marisa", "Marisa")  # project manager
        self.nadia = w.person("nadia", "Nadia")  # not in the project
        client = w.client(CLIENT, "BRPN", 2)
        self.project = w.project(
            "grafica",
            "Birrificio Pinolo - Grafica",
            "BRPG",
            self.elio,
            [self.elio, self.greta, self.ivo, self.marisa],
            {"grafico": [self.greta], "revisore_interno": [self.ivo], "project_manager": [self.marisa]},
            client,
        )
        self.task = None

    def lines(self):
        return [line for _, line in self.w.history(self.elio, self.project, self.task)]

    def turn(self, phase, people, due, moment, mover=None, told=True):
        self.task = check_turn(self.w, self.project, self.task, phase, people, due, moment, mover, self.nadia, told)
        return self.task

    def card(self):
        return [c for c in self.w.projects_list(self.elio)["progetti"] if c["id"] == str(self.project.id)][0]


@pytest.fixture
def path(team):
    with frozen(MONDAY) as clock:
        yield GraphicPath(team, clock)


@pytest.mark.django_db
def test_grafica_from_the_template_to_fatto(path):
    w = path.w
    path.task = w.new_task(path.elio, path.project, TITLE, priority="medium")
    path.turn("informazioni", [path.elio], working(MONDAY, 2), "da_iniziare", mover=path.elio)
    assert w.home(path.marisa)["kind"] == "coordina" and w.sfera(path.marisa).status_code == 200
    w.passa(path.elio, path.project, path.task)
    path.turn("direzione", [path.greta], working(MONDAY, 2), "in_lavorazione")
    w.passa(path.greta, path.project, path.task)
    path.turn("ok_direzione", [path.elio], date(2026, 11, 17), "dal_cliente")
    _, box = w.approval(path.elio, path.project, path.task, esito="inviata")
    assert box["consent"] is False  # a graphic is content: silent consent is possible

    # Silent consent: the reminder on day 12, the proposal from day 16, confirmed by a person of the team.
    assert w.morning(date(2026, 11, 14))["reminders"] == 1
    assert w.notices(path.elio, path.task)[0] == ("cliente", f"Oggi va ricordato a {CLIENT}: {TITLE}.")
    assert w.morning(date(2026, 11, 18))["to_confirm"] == 1
    assert w.notices(path.elio, path.task)[0] == ("cliente", f"Silenzio-assenso da confermare: {TITLE}.")
    assert path.turn("ok_direzione", [path.elio], date(2026, 11, 17), "dal_cliente", told=False)
    w.approval(path.ivo, path.project, path.task, esito="silenzio_assenso")
    path.turn("produzione", [path.greta], working(date(2026, 11, 18), 7), "in_lavorazione")
    assert "Confermata da Ivo. La task passa alla fase Produzione." in path.lines()[-2]
    w.read_all(path.elio, path.greta, path.ivo, path.marisa)

    # A card dragged on Fatto by mistake: it closes, the notice is yellow, the Storico writes the phases skipped.
    w.go(date(2026, 11, 19))
    seen = w.closing(path.greta, path.project, path.task, "produzione")
    assert seen["skipped"] == ["Revisione interna", "Approvazione cliente", "Stampa o consegna"]
    assert seen["skipped_text"] == "Ha saltato Revisione interna, Approvazione cliente e Stampa o consegna."
    assert seen["in_order"] is False and seen["faust"] is False
    task = w.move(path.greta, path.project, path.task, "fatto")
    assert task.completed_at is not None
    assert path.lines()[-1] == (
        "ha chiuso la task, da Produzione. Ha saltato Revisione interna, Approvazione cliente e Stampa o consegna."
    )
    assert home_rows(w.home(path.greta), task) == "fatte"
    assert (path.card()["done"], path.card()["total"]) == (1, 1)
    # Annulla, at once: exactly as it was, without new notices; the Storico writes the return.
    task = w.move(path.greta, path.project, task, "produzione")
    path.turn("produzione", [path.greta], working(date(2026, 11, 18), 7), "in_lavorazione", told=False)
    assert w.notices(path.greta) == [] and w.notices(path.elio) == []
    assert path.lines()[-1] == "ha riaperto la task: torna nella fase Produzione."
    assert home_rows(w.home(path.greta), task) != "fatte"  # no more among the done ones of today
    assert (path.card()["done"], path.card()["total"]) == (0, 1)

    # The review, the client, the print.
    w.passa(path.greta, path.project, path.task)
    path.turn("revisione_interna", [path.greta], working(date(2026, 11, 19), 2), "revisione_interna", path.greta)
    w.look_and_fix(path.project, path.task, [path.ivo], path.greta, [("Il prezzo più grande", "")])
    w.passa(path.greta, path.project, path.task)
    path.turn("approvazione_cliente", [path.elio], date(2026, 12, 4), "dal_cliente")
    w.approval(path.elio, path.project, path.task, esito="inviata")
    w.read_all(path.elio)
    w.go(date(2026, 11, 20))
    w.approval(path.ivo, path.project, path.task, esito="approvata")
    # Elio had the task already in the client's phase: no "Tocca a te" (the same point as
    # test_percorso_video.py::test_the_lead_videomaker_is_told_that_girato_is_hers).
    path.turn("consegna", [path.elio], working(date(2026, 11, 20), 2), "in_lavorazione", told=False)
    assert ("cliente", f"{CLIENT} ha approvato {TITLE}.") in w.notices(path.elio, path.task)
    w.go(date(2026, 11, 24))
    task, sheet = w.passa(path.elio, path.project, path.task)
    assert sheet["closing"]["in_order"] is True
    assert path.lines()[-1] == "ha chiuso la task, da Stampa o consegna."
    # A project with an end counts the whole project (decision of 28 October).
    card = path.card()
    assert (card["continuous"], card["done"], card["total"], card["month"]) == (False, 1, 1, None)
    assert card["progress_text"] == "1 di 1 fatta"
    assert row(w.your_work(path.greta)["done"]["rows"], task) is not None
