# Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""End-to-end path of the Brand template (giro all'indietro del revisore delle regole, 9 November 2026).

The brand of an invented tailor's shop, with the explicit yes of the client at every step: no silent consent
(Condizioni Generali 9.1; decision of 20 October, docs/decisioni.md line 30; specifica 08 sections 2 and 8). After
15 days without an answer the reminder goes to the client and the account is told, the task stays where it is.
Rules: specifica 08; docs/decisioni.md; docs/proposta-notifiche.md; regole_home.py."""

from datetime import date

import pytest

from plane.atlante.tests.percorsi import World, check_turn, frozen, phase_key, working

MONDAY = date(2026, 11, 2)
TITLE = "Brand Atelier Ginestra"
CLIENT = "Atelier Ginestra"


class BrandPath:
    def __init__(self, team, clock):
        self.w = w = World(team, clock)
        self.renata = w.person("renata", "Renata")  # Account
        self.saverio = w.person("saverio", "Saverio")  # graphic designer
        self.tea = w.person("tea", "Tea")  # reviewer
        self.nadia = w.person("nadia", "Nadia")
        client = w.client(CLIENT, "ATGN", 2)
        self.project = w.project(
            "brand",
            "Atelier Ginestra - Brand",
            "ATGB",
            self.renata,
            [self.renata, self.saverio, self.tea],
            {"grafico": [self.saverio], "revisore_interno": [self.tea]},
            client,
        )
        self.task = None

    def lines(self):
        return [line for _, line in self.w.history(self.renata, self.project, self.task)]

    def turn(self, phase, people, due, moment, mover=None, told=True):
        self.task = check_turn(self.w, self.project, self.task, phase, people, due, moment, mover, self.nadia, told)
        return self.task

    def explicit_yes(self, phase):
        """The client's OK of a step: sent, then approved by a person of the team."""
        w = self.w
        assert phase_key(self.project, self.task) == phase
        _, box = w.approval(self.renata, self.project, self.task, esito="inviata")
        assert box["consent"] is True
        w.approval(self.tea, self.project, self.task, esito="approvata")

    def to_the_first_ok(self):
        w = self.w
        self.task = w.new_task(self.renata, self.project, TITLE, priority="medium")
        self.turn("brief", [self.renata], working(MONDAY, 1), "da_iniziare", mover=self.renata)
        w.passa(self.renata, self.project, self.task)
        self.turn("analisi", [self.saverio], working(MONDAY, 5), "in_lavorazione")
        w.passa(self.saverio, self.project, self.task)
        self.turn("ok_analisi", [self.renata], date(2026, 11, 17), "dal_cliente")


@pytest.fixture
def path(team):
    with frozen(MONDAY) as clock:
        yield BrandPath(team, clock)


@pytest.mark.django_db
def test_brand_from_the_template_to_fatto(path):
    w = path.w
    path.to_the_first_ok()
    _, box = w.approval(path.renata, path.project, path.task, esito="inviata")
    assert box["consent"] is True and box["due_on"] == "2026-11-17"
    assert path.lines()[-1] == "Inviato al cliente da Renata: serve il suo sì, senza silenzio-assenso."
    panel = w.home(path.renata)["approvazioni"]
    assert [r["status"] for r in panel] == ["Serve il sì esplicito del cliente"]
    w.read_all(path.renata)

    # Day 12: the reminder, the yes still needed. Day 16: the account is told, the task stays.
    assert w.morning(date(2026, 11, 14))["reminders"] == 1
    assert path.lines()[-1] == (
        "Giorno del promemoria: va ricordato al cliente. Serve il suo sì: senza risposta la task resta ferma."
    )
    assert w.notices(path.renata, path.task) == [("cliente", f"Oggi va ricordato ad {CLIENT}: {TITLE}.")]
    w.read_all(path.renata)
    done = w.morning(date(2026, 11, 18))
    assert (done["late"], done["to_confirm"]) == (1, 0)
    assert w.notices(path.renata, path.task) == [("cliente", f"Serve ancora il sì di {CLIENT}: {TITLE}.")]
    assert path.lines()[-1] == (
        "Sono passati 15 giorni senza risposta: per questo lavoro serve il sì del cliente, la task resta ferma. Va "
        "sollecitato il cliente."
    )
    assert w.approval_refused(path.tea, path.project, path.task, esito="silenzio_assenso") == (
        "Per questo lavoro serve il sì del cliente: niente silenzio-assenso."
    )
    assert phase_key(path.project, path.task) == "ok_analisi"
    assert [r["status"] for r in w.home(path.renata)["approvazioni"]] == ["Serve il sì esplicito del cliente"]
    w.read_all(path.renata, path.saverio)

    # The yes arrives; the creative direction, a "no", the logo.
    w.go(date(2026, 11, 19))
    w.approval(path.tea, path.project, path.task, esito="approvata")
    path.turn("direzione", [path.saverio], working(date(2026, 11, 19), 5), "in_lavorazione")
    w.passa(path.saverio, path.project, path.task)
    w.approval(path.renata, path.project, path.task, esito="inviata")
    w.go(date(2026, 11, 20))
    w.read_all(path.saverio)
    w.approval(
        path.renata,
        path.project,
        path.task,
        esito="modifiche",
        nota="Colori più caldi",
        correzioni=[{"testo": "Palette più calda", "riferimento": "Palette"}],
    )
    path.turn("direzione", [path.saverio], working(date(2026, 11, 20), 5), "in_lavorazione", told=False)
    data = w.reviews(path.saverio, path.project, path.task)
    assert data["reference"] == "elemento"  # the element of the brand
    block = next(b for b in data["blocks"] if b["kind"] == "cliente")
    assert [(c["text"], c["reference"]) for c in block["corrections"]] == [("Palette più calda", "Palette")]
    first = block["corrections"][0]["id"]
    w.reviews(path.saverio, path.project, path.task, azione="fatta", correzione=first, fatta=True)
    w.passa(path.saverio, path.project, path.task)
    path.explicit_yes("ok_direzione")
    path.turn("logo", [path.saverio], working(date(2026, 11, 20), 10), "in_lavorazione")
    w.passa(path.saverio, path.project, path.task)
    path.explicit_yes("ok_logo")
    path.turn("coordinata", [path.saverio], working(date(2026, 11, 20), 5), "in_lavorazione", told=False)

    # Immagine coordinata and Asset, each with the client's explicit yes (Rick, 10 November), Brand manual, the
    # final yes, Fatto.
    w.passa(path.saverio, path.project, path.task)
    path.explicit_yes("ok_coordinata")
    assert phase_key(path.project, path.task) == "asset"
    w.passa(path.saverio, path.project, path.task)
    path.explicit_yes("ok_asset")
    assert phase_key(path.project, path.task) == "manual"
    w.passa(path.saverio, path.project, path.task)
    path.turn("approvazione_cliente", [path.renata], date(2026, 12, 5), "dal_cliente")
    w.approval(path.renata, path.project, path.task, esito="inviata")
    w.approval(path.tea, path.project, path.task, esito="approvata")
    assert phase_key(path.project, path.task) == "fatto"
    assert path.lines()[-1] == "ha chiuso la task, da Approvazione finale."
    card = [c for c in w.projects_list(path.renata)["progetti"] if c["id"] == str(path.project.id)][0]
    assert (card["kind"], card["continuous"], card["done"], card["total"]) == ("Brand", False, 1, 1)


@pytest.mark.django_db
def test_every_step_of_the_brand_has_the_client_s_yes(path):
    """Specifica 08, section 8: "Brand completo. Circa 9 settimane, con un ok del cliente a ogni passaggio"; the table
    says "Ok del cliente" also for 5. Immagine coordinata and 6. Asset, and "Ogni ok del cliente nel brand richiede il
    suo consenso esplicito". After Immagine coordinata the work waits for the client's yes, as after Asset."""
    w = path.w
    path.to_the_first_ok()
    path.explicit_yes("ok_analisi")
    w.passa(path.saverio, path.project, path.task)
    path.explicit_yes("ok_direzione")
    w.passa(path.saverio, path.project, path.task)
    path.explicit_yes("ok_logo")
    assert phase_key(path.project, path.task) == "coordinata"
    w.passa(path.saverio, path.project, path.task)
    _, box = w.approval(path.renata, path.project, path.task)
    # The client's OK on the coordinated image: a box ready to send, with the explicit yes.
    assert (box["status"], box["visible"], box["consent"]) == ("da_inviare", True, True), phase_key(
        path.project, path.task
    )
