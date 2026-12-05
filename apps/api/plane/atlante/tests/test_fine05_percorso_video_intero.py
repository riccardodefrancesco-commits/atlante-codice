# Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Revisore delle regole, giro di fine 0.5 (23 November 2026), parte B: a whole Video, from the template to Fatto, as
specifica 12 asks ("I due revisori", punto a): phases, internal reviews and the client's rounds (one round in the
contract, then the paid ones, "giro extra 1" and "giro extra 2"), the approval with the 15 days, the reminder of the
twelfth day and the silent consent to confirm, a request of the client arrived after the 15 days, Consegna and
Pubblicazione, Fatto, the reopening by the same person (as Annulla) and by another person, Fatto again. At every
step: Home, Il tuo lavoro (list, board, calendar), the calendar of the project, the Sfera (board, calendar of the
releases), Notifiche, Storico, and somebody outside the project who sees nothing.

Rules: specifica 08 (sections 2, 4, 6, 9); docs/decisioni.md, the newest wins (22 October silent consent; 27 October
Standard; 28 October Revisione interna; 29 October "Fatte oggi"; 5-6 November reopening; 10 November rounds, late
request, "Scegli editor e urgenza"; 11 November "Giro extra 1, 2"; 16 November the notice that closes by itself);
docs/proposta-notifiche.md; docs/proposta-chiudere-e-duplicare.md; regole_home.py; regole_sfera.py; specifica 13.
Only invented people and clients."""

from datetime import date, timedelta

import pytest

from plane.atlante.tests.percorsi import World, executors, frozen, home_rows, phase_key, row, working
from plane.db.models import Issue, IssueSubscriber

MONDAY = date(2026, 11, 2)
SHOOTING = date(2026, 11, 13)
PUBLICATION = date(2026, 12, 18)
TITLE = "Reel olio nuovo"
COVER = f"Copertina: {TITLE}"
CLIENT = "Frantoio Ulivo Rosa"


class WholeVideo:
    def __init__(self, team, clock):
        self.w = w = World(team, clock)
        self.acc = w.person("ivo", "Ivo")  # Account, responsible of the tasks
        self.smm = w.person("selma", "Selma")  # social media manager
        self.lead = w.person("leone", "Leone")  # lead videomaker
        self.vm = w.person("vito", "Vito")  # videomaker
        self.ed = w.person("edda", "Edda")  # editor, chosen in Girato
        self.gr = w.person("gaia", "Gaia")  # graphic designer
        self.rev = w.person("remo", "Remo")  # reviewer
        self.pm = w.person("pia", "Pia")  # project manager, follows the reel
        self.out = w.person("otto", "Otto")  # in the workspace, not in the project
        self.team = [self.acc, self.smm, self.lead, self.vm, self.ed, self.gr, self.rev, self.pm]
        self.client = w.client(CLIENT, "FURS", 1)  # one round in the contract: the second request is paid
        self.project = w.project(
            "video",
            "Frantoio Ulivo Rosa - Video",
            "FURV",
            self.acc,
            self.team,
            {
                "social_media_manager": [self.smm],
                "lead_videomaker": [self.lead],
                "videomaker": [self.vm],
                "grafico": [self.gr],
                "revisore_interno": [self.rev],
                "project_manager": [self.pm],
            },
            self.client,
        )
        self.video = self.cover = None
        self.seen_lines = {}

    # Reading

    def phase(self, issue=None):
        return phase_key(self.project, issue or self.video)

    def lines(self, issue=None):
        return [line for _, line in self.w.history(self.acc, self.project, issue or self.video)]

    def new_lines(self, issue=None):
        issue = issue or self.video
        lines = self.lines(issue)
        new = lines[self.seen_lines.get(issue.id, 0) :]
        self.seen_lines[issue.id] = len(lines)
        return new

    def everybody_reads(self):
        self.w.read_all(*self.team, self.w.admin)

    def seen(self, issue, phase, people, moment, line=None, told=None, note=None, kept=False):
        """The task is in `phase`, of `people`, in the `moment` of the Sfera; the Storico has `line` among its new
        lines; each of `people` has `told` among their notices; the Home note of `people` is `note`."""
        w = self.w
        issue = Issue.objects.get(pk=issue.pk)
        where = f"{issue.name}/{phase}"
        assert self.phase(issue) == phase, (where, self.phase(issue))
        assert executors(issue) == {person.id for person in people}, where
        today, due = w.today(), issue.target_date
        assert due is not None, where
        first, last = (min(due, today) - timedelta(days=3)).isoformat(), (due + timedelta(days=3)).isoformat()
        friday = today - timedelta(days=today.weekday()) + timedelta(days=4)
        for person in people:
            found = row(w.your_work(person)["rows"], issue)
            assert found is not None and found["part"] == "adesso", (where, person.first_name)
            card = row(w.board(person)["issues"], issue)
            assert card is not None and card["atlante_moment"] == moment, (where, person.first_name)
            calendar = w.your_calendar(person, first, last)["entries"]
            entries = [(e["day"], e["state"]) for e in calendar if e["id"] == str(issue.id)]
            place = home_rows(w.home(person), issue)
            if kept:  # finished a part today and still theirs: "Fatte oggi" until tomorrow (29 October)
                assert entries == [(today.isoformat(), "fatta")] and place == "fatte", (where, entries, place)
            else:
                assert entries == [(due.isoformat(), "rit" if due < today else "")], (where, person.first_name, entries)
                if due <= friday or due == working(today, 1):
                    assert place is not None and place[1] == "adesso", (where, person.first_name, place)
                    if note is not None:
                        assert place[2] == note, (where, place)
                else:
                    assert place is None, (where, place)
            if told is not None:
                assert told in w.notices(person, issue), (where, person.first_name, w.notices(person, issue))
        late = "rit" if due < today else ""
        entries = w.project_calendar(self.acc, self.project, first, last, "consegna").data["entries"]
        assert [(e["day"], e["state"]) for e in entries if e["id"] == str(issue.id)] == [(due.isoformat(), late)], where
        card = row(w.sfera(self.pm).json()["issues"], issue)
        assert card is not None and card["atlante_moment"] == moment, (where, card and card["atlante_moment"])
        if issue.parent_id is None:
            releases = w.sfera_calendar(self.pm, "2026-12-01", "2026-12-31").data["entries"]
            assert [e["day"] for e in releases if e["id"] == str(issue.id)] == [PUBLICATION.isoformat()], where
            month = w.project_calendar(self.smm, self.project, "2026-12-01", "2026-12-31").data["entries"]
            assert [e["day"] for e in month if e["id"] == str(issue.id)] == [PUBLICATION.isoformat()], where
        new = self.new_lines(issue)
        if line is not None:
            assert any(line in text for text in new), (where, line, new)
        assert row(w.your_work(self.out)["rows"], issue) is None and home_rows(w.home(self.out), issue) is None
        assert w.notices(self.out) == [] and w.sfera(self.out).status_code == 403
        assert w.your_calendar(self.out, first, last, person=people[0])["entries"] == [] if people else True
        self.everybody_reads()
        return issue

    # The client, recorded by the Account

    def send(self, issue, due_days=15):
        w = self.w
        issue, box = w.approval(self.acc, self.project, issue, esito="inviata")
        assert box["status"] == "attesa" and box["due_on"] == (w.today() + timedelta(days=due_days)).isoformat()
        assert box["reminder_on"] == (w.today() + timedelta(days=12)).isoformat()
        assert Issue.objects.get(pk=issue.pk).target_date == w.today() + timedelta(days=due_days)
        return Issue.objects.get(pk=issue.pk)

    def changes(self, note, counts, corrections=()):
        issue, _ = self.w.approval(
            self.acc,
            self.project,
            self.video,
            esito="modifiche",
            nota=note,
            conta=counts,
            correzioni=[{"testo": t, "riferimento": r} for t, r in corrections],
        )
        return Issue.objects.get(pk=self.video.pk)

    def review_round(self, corrections=()):
        """In montaggio, Revisione interna, the reviewer looks (with corrections), the editor ticks them, the client."""
        w = self.w
        video, _ = w.passa(self.ed, self.project, self.video)
        self.seen(video, "revisione_interna", [self.ed], "revisione_interna", "Revisione interna", kept=True)
        for text, reference in corrections:
            w.reviews(self.rev, self.project, video, azione="correzione", testo=text, riferimento=reference)
        data = w.reviews(self.rev, self.project, video, azione="visto")
        if corrections:
            asked = ("correzioni", f"Puoi correggere {TITLE}: {len(corrections)} correzione.")
            assert asked in w.notices(self.ed, video)
            for block in data["blocks"]:
                for correction in block["corrections"] if block["current"] else ():
                    w.reviews(self.ed, self.project, video, azione="fatta", correzione=correction["id"], fatta=True)
        else:
            assert ("nessuna_correzione", f"Hanno guardato tutti, nessuna correzione: {TITLE} può andare avanti.") in (
                w.notices(self.ed, video)
            )
        self.everybody_reads()
        video, _ = w.passa(self.ed, self.project, video)
        soon = Issue.objects.get(pk=video.pk).target_date <= w.today() + timedelta(days=4)
        self.seen(
            video,
            "approvazione_cliente",
            [self.acc],
            "dal_cliente",
            "Approvazione cliente",
            told=("tocca_a_te", f"Tocca a te: {TITLE}, fase Approvazione cliente."),
            note="da mandare al cliente" if soon else None,
        )
        return Issue.objects.get(pk=video.pk)


@pytest.fixture
def path(team):
    with frozen(MONDAY) as clock:
        yield WholeVideo(team, clock)


@pytest.mark.django_db
def test_a_whole_video_from_the_template_to_fatto_and_back(path):
    w = path.w
    acc, smm, lead, vm, ed, gr, rev, pm = (path.acc, path.smm, path.lead, path.vm, path.ed, path.gr, path.rev, path.pm)

    # Monday 2: Selma creates the reel, Standard. Script, hers; the cover for Gaia, with the same delivery.
    video = w.new_task(smm, path.project, TITLE, priority="medium")
    w.choices(smm, path.project, video, riprese=SHOOTING.isoformat(), pubblicazione=PUBLICATION.isoformat())
    path.video = video = Issue.objects.get(pk=video.pk)
    assert video.target_date == working(SHOOTING, -2) == date(2026, 11, 11)
    path.cover = cover = Issue.objects.get(parent=video)
    IssueSubscriber.objects.create(issue=video, subscriber=pm, project_id=path.project.id)  # Pia presses "Segui"
    path.seen(video, "script", [smm], "da_iniziare", "Consegna: 11 novembre 2026")
    path.seen(cover, "grafica_copertina", [gr], "in_lavorazione", None)
    # In arrivo: the reel is on its way to the Account, the videomakers and back to Selma; not to Gaia (the cover
    # is hers), not to the reviewer, not to the editor who is not chosen yet.
    for person, part in ((acc, "arrivo"), (vm, "arrivo"), (lead, "arrivo"), (gr, None), (rev, None), (ed, None)):
        found = row(w.your_work(person)["rows"], video)
        assert (found["part"] if found else None) == part, person.first_name
    assert w.home(pm)["kind"] == "coordina" and w.home(acc)["kind"] == "segue" and w.home(smm)["kind"] == "esegue"

    # Tuesday 3: the script goes to the Account; Wednesday 4 it is sent: 15 calendar days from the sending.
    w.go(date(2026, 11, 3))
    video, _ = w.passa(smm, path.project, video)
    video = path.seen(
        video,
        "approvazione_script",
        [acc],
        "dal_cliente",
        "ha passato la task alla fase Approvazione script.",
        told=("tocca_a_te", f"Tocca a te: {TITLE}, fase Approvazione script."),
    )
    assert row(w.your_work(acc)["rows"], video)["note"] == "da mandare al cliente"
    assert home_rows(w.home(smm), video) == "fatte"
    w.go(date(2026, 11, 4))
    video = path.send(video)
    path.seen(video, "approvazione_script", [acc], "dal_cliente", "La consegna passa al 19 novembre 2026")
    panel = w.home(acc)["approvazioni"]
    assert [(r["id"], r["status"]) for r in panel] == [(str(video.id), "Dal cliente · restano 15 giorni")]

    # Thursday 5: the client asks a micro correction of the script: back to Selma, the round does not count.
    w.go(date(2026, 11, 5))
    video = path.changes("Una parola nel titolo", False)
    path.seen(
        video,
        "script",
        [smm],
        "da_iniziare",
        "Micro correzione: il giro non conta.",
        told=("correzioni", f"{CLIENT} ha chiesto modifiche su {TITLE}: micro correzione."),
    )
    video, _ = w.passa(smm, path.project, video)
    video = path.send(video)
    w.go(date(2026, 11, 6))
    video, _ = w.approval(acc, path.project, video, esito="approvata")
    path.seen(
        video,
        "da_girare",
        [vm],
        "in_lavorazione",
        "Approvata dal cliente, registrato da Ivo. La task passa alla fase Da girare.",
        told=("tocca_a_te", f"Tocca a te: {TITLE}, fase Da girare."),
    )
    assert Issue.objects.get(pk=video.pk).target_date == SHOOTING
    assert Issue.objects.get(pk=cover.pk).target_date == SHOOTING  # the cover follows the video

    # Friday 13, the shooting: Girato, of Leone, with "Scegli editor e urgenza" (16 November).
    w.go(SHOOTING)
    video, _ = w.passa(vm, path.project, video)
    video = path.seen(
        video,
        "girato",
        [lead],
        "in_lavorazione",
        "Girato",
        told=("tocca_a_te", f"Scegli editor e urgenza: {TITLE}, fase Girato."),
    )
    card = row(w.sfera(pm).json()["issues"], video)
    assert card["atlante_choose_role"] == "editor"
    # Leone chooses Edda and Prioritario: the notice closes by itself, the delivery is 3 working days from today.
    w.go(SHOOTING, 10)
    w.choices(lead, path.project, video, editor=[str(ed.id)])
    video = w.patch(lead, path.project, video, priority="high")
    assert video.target_date == working(SHOOTING, 3) == date(2026, 11, 18)
    assert w.notices(lead, video) == [] and w.notice_count(lead)["tutte"] == 0
    assert row(w.sfera(pm).json()["issues"], video)["atlante_choose_role"] is None
    assert row(w.your_work(ed)["rows"], video)["part"] == "arrivo"
    video, _ = w.passa(lead, path.project, video)
    path.seen(
        video,
        "montaggio",
        [ed],
        "in_lavorazione",
        "In montaggio",
        told=("tocca_a_te", f"Tocca a te: {TITLE}, fase In montaggio."),
    )
    assert Issue.objects.get(pk=cover.pk).target_date == date(2026, 11, 18)

    # The cover, meanwhile: Gaia, the review, the client, and the silent consent confirmed (no answer in 15 days).
    w.go(date(2026, 11, 16))
    cover, _ = w.passa(gr, path.project, cover)
    w.reviews(rev, path.project, cover, azione="visto")
    cover, _ = w.passa(gr, path.project, cover)
    cover, box = w.approval(acc, path.project, cover, esito="inviata")
    assert box["due_on"] == "2026-12-01"
    path.everybody_reads()

    # Wednesday 18: Edda passes to Revisione interna; Remo asks one correction; Thursday 19 sent to the client.
    w.go(date(2026, 11, 18))
    video = path.review_round([("Logo più grande nel finale", "0:41")])
    w.go(date(2026, 11, 19))
    video = path.send(video)
    _, box = w.approval(acc, path.project, video)
    assert (box["round"], box["used"], box["included"]) == (1, 0, 1)

    # Friday 20: the client's first request: round 1 of 1, back In montaggio with the same urgency.
    w.go(date(2026, 11, 20))
    video = path.changes("Più olio nel piatto", True, [("Inquadratura dell'olio più lunga", "0:12")])
    assert video.priority == "high" and video.target_date == working(date(2026, 11, 20), 3)
    video = path.seen(
        video,
        "montaggio",
        [ed],
        "in_lavorazione",
        "Comincia il giro di revisione 1 di 1 incluso.",
        told=("correzioni", f"{CLIENT} ha chiesto modifiche su {TITLE}: giro di revisione 1 di 1 incluso."),
        note="correzioni del cliente, giro 1",
    )
    card = row(w.sfera(pm).json()["issues"], video)
    assert (card["atlante_rounds_used"], card["atlante_rounds_included"]) == (1, 1)
    data = w.reviews(ed, path.project, video)
    for block in data["blocks"]:
        for correction in block["corrections"] if block["current"] else ():
            w.reviews(ed, path.project, video, azione="fatta", correzione=correction["id"], fatta=True)
    w.go(date(2026, 11, 23))
    video = path.review_round()
    video = path.send(video)

    # Tuesday 24: the second request is the first paid round, "giro extra 1" everywhere (11 November).
    w.go(date(2026, 11, 24))
    video = path.changes("Musica più allegra", True)
    video = path.seen(
        video,
        "montaggio",
        [ed],
        "in_lavorazione",
        "Comincia il giro extra 1, a pagamento: il contratto comprende 1 giro.",
        told=("correzioni", f"{CLIENT} ha chiesto modifiche su {TITLE}: giro extra 1, a pagamento."),
        note="correzioni del cliente, giro extra 1",
    )
    data = w.reviews(ed, path.project, video)
    assert data["extra"] is True and data["included"] == 1
    card = row(w.sfera(pm).json()["issues"], video)
    assert (card["atlante_rounds_used"], card["atlante_rounds_included"]) == (2, 1)

    # Wednesday 25: sent again. Day 12, the reminder; day 16, silent consent to confirm; nobody confirms.
    w.go(date(2026, 11, 25))
    video = path.review_round()
    video = path.send(video)
    sent = date(2026, 11, 25)
    # The cover first: its 15 days end on 1 December.
    done = w.morning(date(2026, 12, 2))
    assert done["to_confirm"] == 1
    assert ("cliente", f"Silenzio-assenso da confermare: {COVER}.") in w.notices(acc, cover)
    cover, box = w.approval(acc, path.project, cover, esito="silenzio_assenso")
    assert path.phase(cover) == "fatto" and box["status"] == "approvata_auto"
    # After the confirmation a request of the client cannot be recorded any more (10 November).
    assert w.approval_refused(acc, path.project, cover, esito="modifiche", nota="Troppo scura", conta=True)
    path.everybody_reads()
    assert w.morning(sent + timedelta(days=11))["reminders"] == 0
    assert w.morning(sent + timedelta(days=12))["reminders"] == 1  # Monday 7 December
    assert w.notices(acc, video) == [("cliente", f"Oggi va ricordato a {CLIENT}: {TITLE}.")]
    path.everybody_reads()
    assert w.morning(sent + timedelta(days=16))["to_confirm"] == 1  # Friday 11 December
    assert w.notices(acc, video) == [("cliente", f"Silenzio-assenso da confermare: {TITLE}.")]
    assert [r["status"] for r in w.home(acc)["approvazioni"]] == ["Silenzio-assenso da confermare"]
    assert path.phase() == "approvazione_cliente"  # Atlante never approves by itself
    path.everybody_reads()

    # Monday 14: the client answers late with a change. Not confirmed yet: it counts, "giro extra 2" (10-11 November).
    w.go(date(2026, 12, 14))
    video = path.changes("Ultimo piatto più luminoso", True)
    video = path.seen(
        video,
        "montaggio",
        [ed],
        "in_lavorazione",
        "La richiesta è arrivata dopo i 15 giorni, prima che il silenzio-assenso fosse confermato.",
        told=("correzioni", f"{CLIENT} ha chiesto modifiche su {TITLE}: giro extra 2, a pagamento."),
        note="correzioni del cliente, giro extra 2",
    )
    assert any("Comincia il giro extra 2, a pagamento" in line for line in path.lines())
    w.go(date(2026, 12, 15))
    video = path.review_round()
    video = path.send(video)
    w.go(date(2026, 12, 16))
    video, _ = w.approval(acc, path.project, video, esito="approvata")
    path.seen(
        video,
        "pubblicazione",
        [smm],
        "da_pubblicare",
        "La task passa alla fase Schedulato o pubblicato.",
        told=("tocca_a_te", f"Tocca a te: {TITLE}, fase Schedulato o pubblicato."),
    )
    assert Issue.objects.get(pk=video.pk).target_date == PUBLICATION  # the delivery is the publication

    # Friday 18: published, Selma closes it with "Passa a Fatto": in order, the cover is done.
    w.go(PUBLICATION)
    video, sheet = w.passa(smm, path.project, video)
    assert path.phase() == "fatto" and sheet["closing"]["in_order"] is True and sheet["closing"]["subtasks"] == 0
    assert path.lines()[-1] == "ha chiuso la task, da Schedulato o pubblicato."
    assert home_rows(w.home(smm), video) == "fatte"
    assert w.notices(pm, video) == [("chiusa", f"Selma ha chiuso {TITLE}.")]
    assert row(w.sfera(pm).json()["issues"], video)["atlante_moment"] == "fatto"
    dec = w.project_calendar(acc, path.project, "2026-12-01", "2026-12-31").data["entries"]
    assert [(e["id"], e["state"]) for e in dec if e["id"] == str(video.id)] == [(str(video.id), "fatta")]
    card = [c for c in w.projects_list(acc)["progetti"] if c["id"] == str(path.project.id)][0]
    assert (card["done"], card["month"]) == (2, "dicembre")  # the reel and its cover, due in December
    # Back within two minutes by Selma herself: as Annulla, the notice to Pia is taken back (6 November).
    video = w.move(smm, path.project, video, "pubblicazione")
    assert path.phase() == "pubblicazione" and video.completed_at is None and executors(video) == {smm.id}
    assert w.notices(pm, video) == []
    assert path.lines()[-1] == "ha riaperto la task: torna nella fase Schedulato o pubblicato."
    assert home_rows(w.home(smm), video)[1] == "adesso"
    # Closed again, then reopened ten minutes later by Ivo: the notice to Pia stays, Selma has it to do again.
    w.go(PUBLICATION, 11)
    video = w.move(smm, path.project, video, "fatto")
    assert w.notices(pm, video) == [("chiusa", f"Selma ha chiuso {TITLE}.")]
    w.go(PUBLICATION, 11, 10)
    video = w.move(acc, path.project, video, "pubblicazione")
    assert executors(video) == {smm.id} and video.target_date == PUBLICATION
    assert w.notices(pm, video) == [("chiusa", f"Selma ha chiuso {TITLE}.")]
    assert path.lines()[-1] == "ha riaperto la task: torna nella fase Schedulato o pubblicato."
    place = home_rows(w.home(smm), video)
    assert place is not None and place[:2] == ("oggi", "adesso")  # a reopened task leaves "Fatte oggi" (6 November)
    assert row(w.sfera(pm).json()["issues"], video)["atlante_moment"] == "da_pubblicare"
    # Fatto again, from Il tuo lavoro ("ho finito").
    video, _ = w.passa(smm, path.project, video)
    assert path.phase() == "fatto"
    assert row(w.your_work(smm)["done"]["rows"], video) is not None
    assert w.notices(path.out) == []


@pytest.mark.django_db
def test_a_new_urgency_and_a_moved_delivery_in_montaggio(path):
    """docs/proposta-notifiche.md, checks 3 and 4: a new urgency tells nobody; a delivery moved by hand tells who
    executes ("<Chi> ha spostato la consegna..."). Edda is editing; Ivo first changes the urgency (the delivery is
    counted again by the rule), then moves the delivery by hand."""
    w = path.w
    video = w.new_task(path.smm, path.project, TITLE, priority="medium")
    w.choices(path.smm, path.project, video, riprese=SHOOTING.isoformat(), pubblicazione=PUBLICATION.isoformat())
    for who in (path.smm,):
        video, _ = w.passa(who, path.project, video)
    w.approval(path.acc, path.project, video, esito="inviata")
    w.approval(path.acc, path.project, video, esito="approvata")
    video, _ = w.passa(path.vm, path.project, video)
    w.choices(path.lead, path.project, video, editor=[str(path.ed.id)])
    video, _ = w.passa(path.lead, path.project, video)
    assert path.phase(video) == "montaggio"
    path.everybody_reads()
    before = Issue.objects.get(pk=video.pk).target_date
    video = w.patch(path.acc, path.project, video, priority="urgent")
    assert video.target_date != before  # the rule counted it again
    assert all(w.notices(person, video) == [] for person in path.team)  # check 3: nobody is told
    video = w.patch(path.acc, path.project, video, target_date=(video.target_date + timedelta(days=7)).isoformat())
    told = w.notices(path.ed, video)
    assert len(told) == 1 and told[0][1].startswith("Ivo ha spostato la consegna"), told  # check 4
