# Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""End-to-end path of the Video YouTube template (giro all'indietro del revisore delle regole, 9 November 2026).

A tutorial of an invented sailing school, in a project without client and without editor: the pre-production,
the script, the shooting, In montaggio with nobody in the role ("Da assegnare", decision of 22 October), the
responsible who assigns from the Home, the review, the client, closing from the board with the cover still to do
(pezzo 7, scelta 2). Rules: specifica 08 sections 2, 4, 8 and 9; docs/decisioni.md (22, 27, 28 October,
5 November); docs/proposta-notifiche.md; regole_home.py."""

from datetime import date

import pytest

from plane.atlante.tests.percorsi import World, check_turn, executors, frozen, row, working
from plane.db.models import Issue, User

MONDAY = date(2026, 11, 2)
SHOOTING = date(2026, 11, 13)
PUBLICATION = date(2026, 12, 18)
TITLE = "Video tutorial: la vela"


class YouTubePath:
    def __init__(self, team, clock):
        self.w = w = World(team, clock)
        self.ludovica = w.person("ludovica", "Ludovica")  # Account
        self.achille = w.person("achille", "Achille")  # social media manager and reviewer
        self.bianca = w.person("bianca", "Bianca")  # lead videomaker and videomaker
        self.cesare = w.person("cesare", "Cesare")  # graphic designer
        self.dora = w.person("dora", "Dora")  # edits, without the role in the project
        self.nadia = w.person("nadia", "Nadia")  # not in the project
        self.project = w.project(
            "youtube",
            "Scuola di vela Libeccio",
            "SCLV",
            self.ludovica,
            [self.ludovica, self.achille, self.bianca, self.cesare, self.dora],
            {
                "social_media_manager": [self.achille],
                "lead_videomaker": [self.bianca],
                "videomaker": [self.bianca],
                "grafico": [self.cesare],
                "revisore_interno": [self.achille],
            },
        )
        self.video = None

    def lines(self, issue=None):
        return [line for _, line in self.w.history(self.ludovica, self.project, issue or self.video)]

    def turn(self, phase, people, due, moment, mover=None, told=True):
        self.video = check_turn(self.w, self.project, self.video, phase, people, due, moment, mover, self.nadia, told)
        return self.video

    def to_montaggio(self):
        w = self.w
        self.video = w.new_task(self.achille, self.project, TITLE, priority="medium")
        self.turn("preproduzione", [self.bianca], working(MONDAY, 7), "da_iniziare")
        self.cover = Issue.objects.get(parent=self.video)
        assert executors(self.cover) == {self.cesare.id} and self.cover.name == f"Copertina: {TITLE}"
        w.choices(self.achille, self.project, self.video, riprese=SHOOTING.isoformat(),
                  pubblicazione=PUBLICATION.isoformat())
        w.passa(self.bianca, self.project, self.video)
        self.turn("script", [self.achille], working(SHOOTING, -2), "in_lavorazione")
        w.passa(self.achille, self.project, self.video)
        self.turn("approvazione_script", [self.ludovica], date(2026, 11, 17), "dal_cliente")
        _, box = w.approval(self.ludovica, self.project, self.video, esito="inviata")
        assert box["included"] == 2 and box["client_name"] is None  # without client: the usual contract
        w.approval(self.achille, self.project, self.video, esito="approvata")
        self.turn("da_girare", [self.bianca], SHOOTING, "in_lavorazione")
        w.go(SHOOTING)
        w.passa(self.bianca, self.project, self.video)
        self.turn("girato", [self.bianca], working(SHOOTING, 7), "in_lavorazione", mover=self.bianca)
        # Bianca does not choose the editor: In montaggio nobody has the role.
        w.read_all(self.ludovica)
        w.passa(self.bianca, self.project, self.video)

    def to_assign(self):
        w = self.w
        video = Issue.objects.get(pk=self.video.pk)
        assert executors(video) == set() and video.target_date is None
        assert self.lines()[-1] == (
            "Nessuno nel ruolo Editor: la task è da assegnare e chi ci lavorava prima non la tiene. La consegna si "
            "calcola quando qualcuno viene assegnato."
        )
        assert w.notices(self.ludovica, video) == [
            ("da_assegnare", f"Da assegnare: {TITLE} è in In montaggio e nel progetto nessuno ha il ruolo Editor.")
        ]
        home = w.home(self.ludovica)
        assert home["kind"] == "segue"
        panel = row(home["da_assegnare"], video)
        assert panel is not None and panel["missing"] == "l'editor" and panel["urgency_label"] == "Standard (7 gg)"
        assert row(w.your_work(self.bianca)["rows"], video) is None
        w.go(date(2026, 11, 16))
        menu = w.as_(self.ludovica).get(f"/api/atlante/workspaces/spazio-prova/home/assegna/{video.id}/").data
        assert menu["due_text"] == "Standard (7 gg): se la assegni oggi, la consegna è mercoledì 25"
        assert str(self.dora.id) in {person["id"] for person in menu["everybody"]}
        video = w.patch(self.ludovica, self.project, video, assignee_ids=[str(self.dora.id)])
        assert executors(video) == {self.dora.id}
        assert video.target_date == working(date(2026, 11, 16), 7) == date(2026, 11, 25)
        assert self.lines()[-1] == (
            "Esecutore: Dora. Consegna: 25 novembre 2026 (Standard: 7 giorni lavorativi dall'assegnazione)."
        )
        assert row(w.home(self.ludovica)["da_assegnare"], video) is None
        assert Issue.objects.get(pk=self.cover.pk).target_date == video.target_date  # the cover follows
        self.video = video

    def review_client_close(self):
        w = self.w
        w.go(date(2026, 11, 18))
        w.passa(self.dora, self.project, self.video)
        # Who corrects: Dora, who edited the video (test_who_was_assigned_by_hand_corrects_in_the_review).
        (fixer_id,) = executors(Issue.objects.get(pk=self.video.pk))
        fixer = User.objects.get(pk=fixer_id)
        w.look_and_fix(self.project, self.video, [self.achille], fixer)
        w.passa(fixer, self.project, self.video)
        self.turn("approvazione_cliente", [self.ludovica], date(2026, 12, 3), "dal_cliente", mover=fixer)
        w.approval(self.ludovica, self.project, self.video, esito="inviata")
        w.approval(self.achille, self.project, self.video, esito="approvata")
        self.turn("pubblicazione", [self.achille], PUBLICATION, "da_pubblicare", mover=self.achille)
        # Closed from the board with the cover still to do: it closes anyway, the notice is yellow, no Faust
        # (pezzo 7, scelta 2), the Storico writes it.
        w.go(PUBLICATION)
        seen = w.closing(self.achille, self.project, self.video, "pubblicazione")
        assert seen["subtasks"] == 1 and seen["in_order"] is False and seen["faust"] is False
        assert seen["open_text"] == "Resta 1 sotto-task da fare."
        video = w.move(self.achille, self.project, self.video, "fatto")
        assert video.completed_at is not None
        assert self.lines()[-1] == "ha chiuso la task, da Schedulato o pubblicato. Resta 1 sotto-task da fare."
        assert row(w.your_work(self.cesare)["rows"], self.cover)["part"] == "adesso"  # the cover stays to do


@pytest.mark.django_db
def test_who_corrects_is_told_nothing_when_someone_else_moves_the_task_to_the_review(path):
    """Rick, 10 November: at the entry into Revisione interna who corrects gets no "Tocca a te", whatever the way
    the task got there and whoever moved it; only "Puoi correggere" or "nessuna correzione" afterwards. In the test
    of 10 November Rick moved DLVV-6 from the menu Fase and Virginia, assigned by hand, got "Tocca a te ... fase
    Revisione interna": the people kept on the entry of the phase looked new, and the history said the executor
    had passed from her to her."""
    path.to_montaggio()
    path.to_assign()
    w = path.w
    w.read_all(path.dora, path.achille)
    video = w.move(path.ludovica, path.project, path.video, "revisione_interna")
    assert executors(video) == {path.dora.id}
    assert path.lines()[-1].startswith("L'esecutore resta Dora con la fase Revisione interna")
    assert not any("da Dora a Dora" in line for line in path.lines())
    assert w.notices(path.dora, video) == []
    assert [kind for kind, _ in w.notices(path.achille, video)] == ["da_guardare"]
    # Nobody has corrections: Dora hears only that the task can go on.
    w.reviews(path.achille, path.project, video, azione="visto")
    assert [kind for kind, _ in w.notices(path.dora, video)] == ["nessuna_correzione"]

    # Back to In montaggio and again in review, this time with a correction: only "Puoi correggere".
    w.read_all(path.dora, path.achille)
    video = w.move(path.ludovica, path.project, video, "montaggio")
    w.read_all(path.dora)
    video = w.move(path.ludovica, path.project, video, "revisione_interna")
    assert w.notices(path.dora, video) == []
    w.reviews(path.achille, path.project, video, azione="correzione", testo="Titolo più grande", riferimento="0:10")
    w.reviews(path.achille, path.project, video, azione="visto")
    assert [kind for kind, _ in w.notices(path.dora, video)] == ["correzioni"]


@pytest.fixture
def path(team):
    with frozen(MONDAY) as clock:
        yield YouTubePath(team, clock)


@pytest.mark.django_db
def test_youtube_from_the_template_to_fatto(path):
    path.to_montaggio()
    path.to_assign()
    path.review_client_close()


@pytest.mark.django_db
def test_who_was_assigned_by_hand_corrects_in_the_review(path):
    """Decisions of 27 and 28 October (docs/decisioni.md, lines 85 and 101): in Revisione interna who corrects is
    the person of the role of the phase the work comes from; if the role is empty, who did the work in that phase;
    otherwise the responsible. Dora edited the video (assigned by hand, nobody has the role Editor)."""
    path.to_montaggio()
    path.to_assign()
    path.w.go(date(2026, 11, 18))
    path.w.passa(path.dora, path.project, path.video)
    video = Issue.objects.get(pk=path.video.pk)
    # The entry into In montaggio recorded nobody; the assignment by hand afterwards is kept on that entry.
    assert executors(video) == {path.dora.id}
