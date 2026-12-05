# Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""End-to-end path of the Sito web template (giro all'indietro del revisore delle regole, 9 November 2026).

The site of an invented brick kiln: the presentation to the client with the explicit yes and a "no" first, the
technical collection, the environment, the production, the review, the second yes (never silent consent:
decision of 20 October, specifica 08 section 7), the go-live and the bug check, Fatto. Rules: specifica 08
sections 2, 7 and 9; docs/decisioni.md; docs/proposta-notifiche.md."""

from datetime import date

import pytest

from plane.atlante.tests.percorsi import World, check_turn, frozen, phase_key, working
from plane.db.models import Issue

MONDAY = date(2026, 11, 2)
TITLE = "Sito Fornace Lavanda"
CLIENT = "Fornace Lavanda"


class SitePath:
    def __init__(self, team, clock):
        self.w = w = World(team, clock)
        self.umberto = w.person("umberto", "Umberto")  # Account
        self.vera = w.person("vera", "Vera")  # graphic designer
        self.zeno = w.person("zeno", "Zeno")  # web developer
        self.olga = w.person("olga", "Olga")  # reviewer
        self.nadia = w.person("nadia", "Nadia")
        client = w.client(CLIENT, "FRLV", 2)
        self.project = w.project(
            "sito",
            "Fornace Lavanda - Sito",
            "FRLS",
            self.umberto,
            [self.umberto, self.vera, self.zeno, self.olga],
            {"grafico": [self.vera], "sviluppatore": [self.zeno], "revisore_interno": [self.olga]},
            client,
        )
        self.task = None

    def lines(self):
        return [line for _, line in self.w.history(self.umberto, self.project, self.task)]

    def turn(self, phase, people, due, moment, mover=None, told=True):
        self.task = check_turn(self.w, self.project, self.task, phase, people, due, moment, mover, self.nadia, told)
        return self.task

    def to_presentation(self):
        w = self.w
        self.task = w.new_task(self.umberto, self.project, TITLE, priority="medium")
        self.turn("analisi", [self.umberto], working(MONDAY, 3), "da_iniziare", mover=self.umberto)
        w.passa(self.umberto, self.project, self.task)
        self.turn("design_copy", [self.vera], working(MONDAY, 10), "in_lavorazione")
        w.passa(self.vera, self.project, self.task)
        self.turn("presentazione", [self.umberto], date(2026, 11, 17), "dal_cliente")
        _, box = w.approval(self.umberto, self.project, self.task, esito="inviata")
        assert box["consent"] is True


@pytest.fixture
def path(team):
    with frozen(MONDAY) as clock:
        yield SitePath(team, clock)


@pytest.mark.django_db
def test_site_from_the_template_to_fatto(path):
    w = path.w
    path.to_presentation()
    w.go(date(2026, 11, 4))
    w.read_all(path.vera)
    w.approval(path.umberto, path.project, path.task, esito="modifiche", nota="Meno rosso, più lavanda")
    assert phase_key(path.project, path.task) == "design_copy"
    assert ("correzioni", f"{CLIENT} ha chiesto modifiche su {TITLE}: giro di revisione 1 di 2 inclusi.") in w.notices(
        path.vera, path.task
    )
    w.passa(path.vera, path.project, path.task)
    w.approval(path.umberto, path.project, path.task, esito="inviata")
    # No silent consent for a site, even after 15 days.
    w.morning(date(2026, 11, 20))
    assert w.approval_refused(path.olga, path.project, path.task, esito="silenzio_assenso") == (
        "Per questo lavoro serve il sì del cliente: niente silenzio-assenso."
    )
    assert phase_key(path.project, path.task) == "presentazione"
    w.approval(path.olga, path.project, path.task, esito="approvata")
    path.turn("raccolta_tecnica", [path.umberto], working(date(2026, 11, 20), 5), "in_lavorazione", told=False)
    w.passa(path.umberto, path.project, path.task)
    path.turn("ambiente", [path.zeno], working(date(2026, 11, 20), 3), "in_lavorazione")
    w.passa(path.zeno, path.project, path.task)
    path.turn("produzione", [path.zeno], working(date(2026, 11, 20), 15), "in_lavorazione", told=False)
    w.go(date(2026, 11, 30))
    w.passa(path.zeno, path.project, path.task)
    path.turn("revisione_interna", [path.zeno], working(date(2026, 11, 30), 2), "revisione_interna", told=False)
    data = w.reviews(path.olga, path.project, path.task)
    assert data["reference"] == "pagina"  # the page of the site
    w.look_and_fix(path.project, path.task, [path.olga], path.zeno, [("Il modulo contatti non invia", "Contatti")])
    w.passa(path.zeno, path.project, path.task)
    path.turn("approvazione_cliente", [path.umberto], date(2026, 12, 15), "dal_cliente")
    _, box = w.approval(path.umberto, path.project, path.task, esito="inviata")
    assert box["consent"] is True
    w.go(date(2026, 12, 2))
    w.approval(path.olga, path.project, path.task, esito="approvata")
    path.turn("messa_online", [path.zeno], working(date(2026, 12, 2), 1), "in_lavorazione")
    w.go(date(2026, 12, 3))
    w.passa(path.zeno, path.project, path.task)
    path.turn("controllo_bug", [path.zeno], working(date(2026, 12, 3), 10), "in_lavorazione", told=False)
    task, sheet = w.passa(path.zeno, path.project, path.task)
    assert sheet["closing"]["in_order"] is True and phase_key(path.project, task) == "fatto"
    assert path.lines()[-1] == "ha chiuso la task, da Controllo bug."


@pytest.mark.django_db
def test_after_the_no_about_one_week_to_redo(path):
    """Specifica 08, section 7, phase 3 Presentazione al cliente: "Se il cliente dice no, circa 1 settimana per
    rifare". Back in Design e copy the template counts 5 working days, not its 10 of the first time."""
    path.to_presentation()
    path.w.go(date(2026, 11, 4))
    path.w.approval(path.umberto, path.project, path.task, esito="modifiche", nota="Meno rosso")
    assert Issue.objects.get(pk=path.task.pk).target_date == working(date(2026, 11, 4), 5)
