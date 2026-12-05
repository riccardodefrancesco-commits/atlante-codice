# Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""End-to-end path of the Post template (giro all'indietro del revisore delle regole, 9 November 2026).

A carousel of an invented boat yard: the structure 10 working days before the publication (approved with the
validation of version 1, decision of 26 October), the client's OK, the graphics waiting for the client's
materials (article 5.4), the internal review, a revision round beyond the contract, the "Scadenze" rule, closing
with "ho finito". Rules: specifica 08 sections 2, 5 and 9; docs/decisioni.md; docs/proposta-notifiche.md;
regole_home.py, regole_sfera.py."""

from datetime import date

import pytest

from plane.atlante.models import TaskType
from plane.atlante.tests.percorsi import World, check_turn, executors, frozen, home_rows, row, working

MONDAY = date(2026, 11, 2)
PUBLICATION = date(2026, 11, 27)
TITLE = "Carosello nuove barche"
CLIENT = "Corallo Nautica"


class PostPath:
    def __init__(self, team, clock):
        self.w = w = World(team, clock)
        self.fiorella = w.person("fiorella", "Fiorella")  # Account
        self.gaia = w.person("gaia", "Gaia")  # social media manager and reviewer
        self.enea = w.person("enea", "Enea")  # graphic designer
        self.nadia = w.person("nadia", "Nadia")  # not in the project
        self.client_id = w.client(CLIENT, "CRLN", 1)
        self.project = w.project(
            "post",
            "Corallo Nautica - Social",
            "CRLS",
            self.fiorella,
            [self.fiorella, self.gaia, self.enea],
            {"social_media_manager": [self.gaia], "grafico": [self.enea], "revisore_interno": [self.gaia]},
            self.client_id,
        )
        self.post = None

    def lines(self):
        return [line for _, line in self.w.history(self.fiorella, self.project, self.post)]

    def turn(self, phase, people, due, moment, mover=None, told=True):
        self.post = check_turn(self.w, self.project, self.post, phase, people, due, moment, mover, self.nadia, told)
        return self.post

    def to_graphics(self):
        w = self.w
        self.post = w.new_task(self.gaia, self.project, TITLE, priority="medium")
        w.choices(self.gaia, self.project, self.post, pubblicazione=PUBLICATION.isoformat())
        # The structure 10 working days before the publication.
        self.turn("struttura", [self.gaia], working(PUBLICATION, -10), "da_iniziare", mover=self.gaia)
        assert self.post.target_date == date(2026, 11, 13)
        w.passa(self.gaia, self.project, self.post)
        self.turn("approvazione_struttura", [self.fiorella], date(2026, 11, 17), "dal_cliente")
        w.approval(self.fiorella, self.project, self.post, esito="inviata")
        w.go(date(2026, 11, 4))
        w.approval(self.fiorella, self.project, self.post, esito="approvata")
        self.turn("in_grafica" if False else "grafica", [self.enea], working(date(2026, 11, 4), 7), "in_lavorazione")
        w.read_all(self.fiorella, self.gaia, self.enea)

    def materials(self):
        """Article 5.4: while the photos are missing the delivery days do not run; they start from the arrival."""
        w = self.w
        post, box = w.materials(self.enea, self.project, self.post, azione="mancano", cosa="le foto delle barche")
        assert post.target_date is None and box["stops_deadline"] is True
        assert self.lines()[-1] == (
            "In attesa dei materiali del cliente: mancano le foto delle barche. Richiesti il 4 novembre 2026, segnato "
            "da Enea. I giorni di consegna partono quando arrivano tutti i materiali, come dice l'articolo 5.4 delle "
            "Condizioni Generali."
        )
        assert row(w.your_work(self.enea)["rows"], post)["group"] == "senza"
        assert home_rows(w.home(self.enea), post) is None  # no delivery: nothing to do by a day
        w.go(date(2026, 11, 9))
        post, box = w.materials(self.fiorella, self.project, post, azione="arrivati")
        assert box is None
        assert post.target_date == working(date(2026, 11, 9), 7) == date(2026, 11, 18)
        assert self.lines()[-1] == (
            "Materiali del cliente arrivati, segnato da Fiorella. Consegna: 18 novembre 2026 (Standard: 7 giorni "
            "lavorativi dall'arrivo dei materiali)."
        )
        self.post = post

    def review_and_client(self):
        w = self.w
        w.go(date(2026, 11, 16))
        w.passa(self.enea, self.project, self.post)
        self.turn("revisione_interna", [self.enea], working(date(2026, 11, 16), 2), "revisione_interna", self.enea)
        assert ("da_guardare", f"Da guardare: {TITLE} è in Revisione interna.") in w.notices(self.gaia, self.post)
        data = w.reviews(self.gaia, self.project, self.post)
        assert data["reference"] == "immagine"  # posts: the image with the marks, no field
        w.look_and_fix(self.project, self.post, [self.gaia], self.enea, [("Il logo più in alto", "")])
        assert ("correzioni", f"Puoi correggere {TITLE}: 1 correzione.") in w.notices(self.enea, self.post)
        w.passa(self.enea, self.project, self.post)
        # 15 calendar days for the client: after the publication of 27 November, the responsible is told.
        self.turn("approvazione_cliente", [self.fiorella], date(2026, 12, 1), "dal_cliente")
        assert (
            "consegna_spostata",
            f"La consegna di {TITLE} è dopo la Pubblicazione del 27 novembre 2026.",
        ) in w.notices(self.fiorella, self.post)
        assert "La consegna (1 dicembre 2026) è dopo la Pubblicazione (27 novembre 2026)." in self.lines()[-1]
        _, box = w.approval(self.fiorella, self.project, self.post, esito="inviata")
        assert (box["round"], box["included"]) == (1, 1)
        w.read_all(self.fiorella, self.gaia, self.enea)

        # The client wants a full round: it is the one round of the contract, free (Rick, 10 November: a round is a
        # request for changes; before, the first request with one round in the contract was already paid).
        w.go(date(2026, 11, 17))
        w.approval(self.fiorella, self.project, self.post, esito="modifiche", nota="Barche più grandi", conta=True)
        self.turn("grafica", [self.enea], working(date(2026, 11, 17), 7), "in_lavorazione", told=False)
        assert w.notices(self.enea, self.post) == [
            ("correzioni", f"{CLIENT} ha chiesto modifiche su {TITLE}: giro di revisione 1 di 1 incluso.")
        ]
        assert any("Comincia il giro di revisione 1 di 1 incluso." in line for line in self.lines())
        data = w.reviews(self.enea, self.project, self.post)
        assert (data["round"], data["included"], data["extra"]) == (1, 1, False)
        mine = row(w.your_work(self.enea)["rows"], self.post)
        assert mine["part"] == "adesso" and mine["note"] == "correzioni del cliente, giro 1"
        w.go(date(2026, 11, 18))
        w.passa(self.enea, self.project, self.post)
        w.look_and_fix(self.project, self.post, [self.gaia], self.enea)
        w.passa(self.enea, self.project, self.post)
        _, box = w.approval(self.fiorella, self.project, self.post, esito="inviata")
        assert (box["round"], box["used"], box["included"]) == (2, 1, 1)  # file _2; the one round is used
        w.read_all(self.enea)
        # A second request: the round of the contract is used, this one is extra, paid.
        w.approval(self.fiorella, self.project, self.post, esito="modifiche", nota="Sfondo più chiaro", conta=True)
        assert w.notices(self.enea, self.post) == [
            ("correzioni", f"{CLIENT} ha chiesto modifiche su {TITLE}: giro extra 1, a pagamento.")
        ]
        assert any(
            "Comincia il giro extra 1, a pagamento: il contratto comprende 1 giro." in line for line in self.lines()
        )
        assert w.reviews(self.enea, self.project, self.post)["extra"] is True
        # The orange note of the Home says "giro extra 1" like the card and the history, never "giro 2" (test of
        # 10 November, second round).
        assert row(w.your_work(self.enea)["rows"], self.post)["note"] == "correzioni del cliente, giro extra 1"
        w.passa(self.enea, self.project, self.post)
        w.look_and_fix(self.project, self.post, [self.gaia], self.enea)
        w.passa(self.enea, self.project, self.post)
        w.approval(self.fiorella, self.project, self.post, esito="inviata")
        w.read_all(self.fiorella)
        w.go(date(2026, 11, 19))
        w.approval(self.fiorella, self.project, self.post, esito="approvata")
        # Recorded by Fiorella herself: no notice to her; Gaia publishes on the publication date.
        self.turn("pubblicazione", [self.gaia], PUBLICATION, "da_pubblicare")
        assert w.notices(self.fiorella, self.post) == []
        w.read_all(self.fiorella, self.gaia, self.enea)

    def deadlines_and_close(self):
        """The "Scadenze" rule: the working day before, a reminder to who executes; the first working day after, if
        still open, "in ritardo" to who executes only, once (decision of 28 October)."""
        w = self.w
        w.morning(date(2026, 11, 26))
        reminder = ("promemoria", f"Promemoria: {TITLE}, consegna il 27 novembre 2026.")
        assert w.notices(self.gaia, self.post) == [reminder]
        w.read_all(self.gaia)
        w.morning(date(2026, 11, 30))
        assert w.notices(self.gaia, self.post) == [("in_ritardo", f"{TITLE} è in ritardo da venerdì 27.")]
        assert w.notices(self.fiorella, self.post) == []
        assert home_rows(w.home(self.gaia), self.post) == ("ritardo", "adesso", "")
        w.read_all(self.gaia)
        w.morning(date(2026, 12, 1))
        assert w.notices(self.gaia, self.post) == []  # once
        # "ho finito" in Il tuo lavoro, at the last phase: closed at once.
        mine = row(w.your_work(self.gaia)["rows"], self.post)
        assert mine["pass"]["closes"] is True and mine["pass"]["name"] == "Fatto"
        post, sheet = w.passa(self.gaia, self.project, self.post)
        assert sheet["closing"]["in_order"] is True
        assert self.lines()[-1] == "ha chiuso la task, da Schedulato o pubblicato."
        assert home_rows(w.home(self.gaia), post) == "fatte"
        card = [c for c in w.projects_list(self.fiorella)["progetti"] if c["id"] == str(self.project.id)][0]
        # A continuous project counts the tasks with the delivery in the month: the post was due in November.
        assert card["continuous"] is True


@pytest.mark.django_db
def test_a_cover_in_a_project_of_posts_never_comes_to_who_publishes(path):
    """Test of 10 November, BTMS-5: a task of the kind Copertina ends with its approval and goes to Fatto in every
    model (specifica 08, section 6), so in a project with the model of the posts it is not "in arrivo" for the
    social media manager, who publishes. A post in the same phase is."""
    path.to_graphics()
    w = path.w
    cover = w.new_task(path.gaia, path.project, "Copertina del video del varo", priority="medium")
    TaskType.objects.update_or_create(issue=cover, defaults={"kind": "copertina"})
    cover = w.move(path.fiorella, path.project, cover, "grafica")
    assert executors(cover) == {path.enea.id}
    coming = {r["id"] for r in w.your_work(path.gaia)["rows"] if r["part"] == "arrivo"}
    assert str(path.post.id) in coming and str(cover.id) not in coming
    entries = w.your_calendar(path.gaia, "2026-11-02", "2026-11-30")["entries"]
    # In the calendar it is only among what Gaia has done (she had it in Da pianificare), never "in arrivo".
    assert {e["state"] for e in entries if e["id"] == str(cover.id)} <= {"fatta"}
    assert "arrivo" in {e["state"] for e in entries if e["id"] == str(path.post.id)}
    # Approved by the client, the cover is done: it never reaches Pubblicazione.
    cover = w.move(path.fiorella, path.project, cover, "approvazione_cliente")
    w.approval(path.fiorella, path.project, cover, esito="inviata")
    cover, _ = w.approval(path.fiorella, path.project, cover, esito="approvata")
    assert cover.state.group == "completed"


@pytest.fixture
def path(team):
    with frozen(MONDAY) as clock:
        yield PostPath(team, clock)


@pytest.mark.django_db
def test_post_from_the_template_to_fatto(path):
    path.to_graphics()
    path.materials()
    path.review_and_client()
    path.deadlines_and_close()


@pytest.mark.django_db
def test_one_round_in_the_contract_is_singular(path):
    """docs/regole/coerenza.md (singolare e plurale giusti, come in regole_home: "1 consegna", "2 consegne") and
    the rule of 10 November: with one round in the contract the second request is the first paid. The Storico
    says "il contratto comprende 1 giro"."""
    path.to_graphics()
    path.materials()
    path.review_and_client()
    assert any("il contratto comprende 1 giro." in line for line in path.lines())
