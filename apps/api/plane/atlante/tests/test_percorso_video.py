# Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""End-to-end path of the Video template (giro all'indietro del revisore delle regole, 9 November 2026).

A reel of an invented ice-cream maker goes from the creation of the project to Fatto through the addresses the
interface calls, and at every step the test reads what the people see. The expectations come from the rules:
docs/specifica/08-fasi-dei-contenuti.md (sections 2, 4, 6, 9), docs/decisioni.md (the newest wins),
docs/proposta-notifiche.md ("Chi riceve cosa"), docs/proposta-chiudere-e-duplicare.md (first part),
design-system/sorgenti/regole_home.py and regole_sfera.py, docs/specifica/13-design-system.md.

Where Atlante does not follow a rule the check stands in a test of its own, marked xfail(strict=True): the path
keeps running, the defect stays written."""

from datetime import date, timedelta
from unittest import mock

import pytest

from plane.atlante import closing
from plane.atlante.tests.percorsi import World, executors, frozen, home_rows, row, text, working
from plane.db.models import Issue, IssueActivity, IssueSubscriber

MONDAY = date(2026, 11, 2)
SHOOTING = date(2026, 11, 6)
PUBLICATION = date(2026, 12, 18)
TITLE = "Reel gelato al pistacchio"
COVER = f"Copertina: {TITLE}"
CLIENT = "Orsa Bruna Gelati"


def people(world):
    return {
        "ottavia": world.person("ottavia", "Ottavia"),  # Account: the responsible of the tasks
        "bruno": world.person("bruno", "Bruno"),  # social media manager and reviewer
        "ilaria": world.person("ilaria", "Ilaria"),  # lead videomaker
        "pietro": world.person("pietro", "Pietro"),  # videomaker
        "serena": world.person("serena", "Serena"),  # editor, chosen on the task
        "tommaso": world.person("tommaso", "Tommaso"),  # graphic designer
        "marta": world.person("marta", "Marta"),  # reviewer
        "lorenzo": world.person("lorenzo", "Lorenzo"),  # project manager
        "nadia": world.person("nadia", "Nadia"),  # in the workspace, not in the project
    }


class VideoPath:
    """The steps of the path; each one acts through the addresses and checks what the people see."""

    def __init__(self, team, clock):
        self.w = w = World(team, clock)
        p = people(w)
        self.p = p
        self.client_id = w.client(CLIENT, "ORSB", 2)  # two rounds in the contract: two requests for changes, the third is paid
        members = [p[h] for h in ("ottavia", "bruno", "ilaria", "pietro", "serena", "tommaso", "marta", "lorenzo")]
        self.project = w.project(
            "video",
            "Orsa Bruna - Video",
            "ORSV",
            p["ottavia"],
            members,
            {
                "social_media_manager": [p["bruno"]],
                "lead_videomaker": [p["ilaria"]],
                "videomaker": [p["ilaria"], p["pietro"]],
                "revisore_interno": [p["bruno"], p["marta"]],
                "grafico": [p["tommaso"]],
                "project_manager": [p["lorenzo"]],
            },
            self.client_id,
        )
        self.video = self.cover = None

    # helpers

    def state(self, issue=None):
        issue = Issue.objects.get(pk=(issue or self.video).pk)
        phase = {state.id: key for key, state in self.project.states.items()}[issue.state_id]
        return phase, issue

    def lines(self, issue=None):
        return [line for _, line in self.w.history(self.p["ottavia"], self.project, issue or self.video)]

    def notices(self, who, issue=None):
        return self.w.notices(self.p[who], issue or self.video)

    def sfera_moment(self, viewer, issue=None):
        response = self.w.sfera(viewer)
        assert response.status_code == 200, response.content
        found = [i for i in response.json()["issues"] if i["id"] == str((issue or self.video).id)]
        return found[0]["atlante_moment"] if found else None

    def card(self, viewer):
        cards = [c for c in self.w.projects_list(viewer)["progetti"] if c["id"] == str(self.project.id)]
        return cards[0] if cards else None

    def everybody_reads(self):
        self.w.read_all(*self.p.values(), self.w.admin)

    # 1. The task is created: Script, Bruno, the cover for Tommaso

    def create(self):
        w, p = self.w, self.p
        # The interface sends Standard (packages/constants/src/issue/modal.ts): decision of 27 October.
        self.video = w.new_task(p["bruno"], self.project, TITLE, priority="medium")
        phase, video = self.state()
        assert phase == "script" and executors(video) == {p["bruno"].id}
        # Without the date of the shooting, the urgency counts: Standard, 7 working days.
        assert video.target_date == working(MONDAY, 7)
        cover = Issue.objects.get(parent=video)
        self.cover = cover
        assert cover.name == COVER
        assert self.state(cover)[0] == "grafica_copertina" and executors(cover) == {p["tommaso"].id}
        assert cover.target_date == video.target_date  # the same delivery as the video (section 6)
        assert "Ilaria, Pietro" in cover.description_html  # the videomakers, to ask the information
        # Who comes next is told; who created the task already knows.
        assert self.notices("tommaso", cover) == [("tocca_a_te", f"Tocca a te: {COVER}, fase Copertina in grafica.")]
        assert self.notices("bruno") == []
        lines = self.lines()
        assert lines[0].startswith("Esecutore: Bruno, con la fase Script (ruolo Social media manager del progetto).")
        assert lines[1] == f"Creata la task della copertina: ORSV-{cover.sequence_id}."

        # Bruno writes the dates of the task: the script is due 2 working days before the shooting.
        w.choices(p["bruno"], self.project, video, riprese=SHOOTING.isoformat(), pubblicazione=PUBLICATION.isoformat())
        _, video = self.state()
        assert video.target_date == working(SHOOTING, -2) == date(2026, 11, 4)
        assert Issue.objects.get(pk=cover.pk).target_date == video.target_date
        assert "Aggiornato. Consegna: 4 novembre 2026 (2 giorni lavorativi prima della data delle riprese)." in (
            self.lines()
        )

        # Lorenzo presses "Segui": without a part he gets only the comments and the closing (proposta-notifiche).
        IssueSubscriber.objects.create(issue=video, subscriber=p["lorenzo"], project_id=self.project.id)

        # What they see.
        assert home_rows(w.home(p["bruno"]), video) == ("settimana", "adesso", "")
        assert home_rows(w.home(p["tommaso"]), cover) == ("settimana", "adesso", "")
        mine = w.your_work(p["ilaria"])["rows"]
        assert row(mine, video)["part"] == "arrivo"  # Da girare and Girato are hers later
        assert row(w.your_work(p["ottavia"])["rows"], video)["part"] == "arrivo"  # the client's phases
        assert row(w.your_work(p["serena"])["rows"], video) is None  # nobody is editor yet
        assert row(w.your_work(p["nadia"])["rows"], video) is None
        assert home_rows(w.home(p["nadia"]), video) is None
        assert self.sfera_moment(w.admin) == "da_iniziare"
        assert self.sfera_moment(p["lorenzo"]) == "da_iniziare"
        sfera = w.sfera(p["lorenzo"]).json()
        assert sfera["admin"] is False and str(self.project.id) in sfera["followed_project_ids"]
        assert self.sfera_moment(w.admin, cover) == "in_lavorazione"
        assert w.sfera(p["bruno"]).status_code == 403
        assert w.sfera(p["nadia"]).status_code == 403
        dec = w.project_calendar(p["ottavia"], self.project, "2026-12-01", "2026-12-31").data["entries"]
        assert [(e["id"], e["day"], e["state"]) for e in dec] == [(str(video.id), "2026-12-18", "")]
        nov = w.project_calendar(p["ottavia"], self.project, "2026-11-02", "2026-11-30", "consegna").data["entries"]
        assert {(e["id"], e["day"]) for e in nov} == {(str(video.id), "2026-11-04"), (str(cover.id), "2026-11-04")}
        assert w.project_calendar(p["nadia"], self.project, "2026-12-01", "2026-12-31").status_code in (403, 404)
        mine = w.your_calendar(p["bruno"], "2026-11-02", "2026-11-30")["entries"]
        assert [(e["day"], e["state"]) for e in mine if e["id"] == str(video.id)] == [("2026-11-04", "")]
        assert w.your_calendar(p["nadia"], "2026-11-02", "2026-11-30", person=p["bruno"])["entries"] == []
        card = self.card(p["ottavia"])
        assert (card["kind"], card["continuous"], card["done"], card["total"]) == ("Video", True, 0, 2)
        assert card["release"] == PUBLICATION.isoformat()
        # Who is who in the Home (regole_home, "Chi è chi").
        assert w.home(p["ottavia"])["kind"] == "segue" and w.home(p["lorenzo"])["kind"] == "coordina"
        assert w.home(p["bruno"])["kind"] == "esegue" and w.home(p["nadia"])["kind"] == "esegue"
        assert "chi_libero" in w.home(p["lorenzo"])["panels"] and "chi_libero" not in w.home(p["bruno"])["panels"]
        assert "approvazioni" in w.home(p["ottavia"])["panels"]
        self.everybody_reads()

    # 2. The script to the client and back

    def script_to_client(self):
        w, p = self.w, self.p
        video, _ = w.passa(p["bruno"], self.project, self.video)
        phase, video = self.state()
        assert phase == "approvazione_script" and executors(video) == {p["ottavia"].id}
        assert self.notices("ottavia") == [("tocca_a_te", f"Tocca a te: {TITLE}, fase Approvazione script.")]
        assert home_rows(w.home(p["bruno"]), video) == "fatte"
        assert row(w.your_work(p["ottavia"])["rows"], video)["note"] == "da mandare al cliente"
        assert w.home(p["ottavia"])["approvazioni"] == []  # only the works already sent
        assert self.sfera_moment(w.admin) == "dal_cliente"
        assert "ha passato la task alla fase Approvazione script." in self.lines()
        _, box = w.approval(p["ottavia"], self.project, video)
        assert box["status"] == "da_inviare" and box["visible"] and box["consent"] is False
        # Nothing to answer before it is sent.
        assert "Inviato al cliente" in w.approval_refused(p["bruno"], self.project, video, esito="approvata")

        video, box = w.approval(p["ottavia"], self.project, video, esito="inviata")
        assert box["status"] == "attesa" and box["sent_on"] == MONDAY.isoformat()
        assert box["reminder_on"] == "2026-11-14" and box["due_on"] == "2026-11-17"  # the day of sending does not count
        sent = "Inviato al cliente da Ottavia: ha tempo fino al 17 novembre 2026 compreso per rispondere."
        assert sent in self.lines()
        panel = w.home(p["ottavia"])["approvazioni"]
        assert [(r["id"], r["status"]) for r in panel] == [(str(video.id), "Dal cliente · restano 15 giorni")]
        self.everybody_reads()

        # Tuesday: the client approves; Bruno records it (the whole team can).
        w.go(MONDAY + timedelta(days=1))
        video, box = w.approval(p["bruno"], self.project, video, esito="approvata")
        phase, video = self.state()
        assert phase == "da_girare" and executors(video) == {p["ilaria"].id, p["pietro"].id}
        assert video.target_date == SHOOTING
        assert Issue.objects.get(pk=self.cover.pk).target_date == SHOOTING
        assert "Approvata dal cliente, registrato da Bruno. La task passa alla fase Da girare." in self.lines()
        assert self.notices("ottavia") == [("cliente", f"{CLIENT} ha approvato {TITLE}.")]
        for who in ("ilaria", "pietro"):
            assert self.notices(who) == [("tocca_a_te", f"Tocca a te: {TITLE}, fase Da girare.")]
        assert w.home(p["ottavia"])["approvazioni"] == []
        assert self.sfera_moment(w.admin) == "in_lavorazione"
        self.everybody_reads()

    # 3. Shooting, then the lead videomaker chooses editor and urgency

    def shoot_and_choose(self):
        w, p = self.w, self.p
        w.go(SHOOTING)
        video, _ = w.passa(p["pietro"], self.project, self.video)
        phase, video = self.state()
        assert phase == "girato" and executors(video) == {p["ilaria"].id}
        assert video.target_date == working(SHOOTING, 7)  # Standard from today
        assert home_rows(w.home(p["pietro"]), video) == "fatte"
        # In his calendar the task stays, green, on the day he finished his part (specifica 13, calendario).
        mine = w.your_calendar(p["pietro"], "2026-11-02", "2026-11-30")["entries"]
        assert [(e["day"], e["state"]) for e in mine if e["id"] == str(video.id)] == [("2026-11-06", "fatta")]
        board = {i["id"]: i for i in w.board(p["pietro"])["issues"]}
        card = board[str(video.id)]
        assert (card["atlante_part"], card["atlante_done_on"]) == ("fatta", "2026-11-06")

        w.choices(p["ilaria"], self.project, video, editor=[str(p["serena"].id)])
        assert row(w.your_work(p["serena"])["rows"], video)["part"] == "arrivo"
        video = w.patch(p["ilaria"], self.project, video, priority="high")
        assert video.target_date == working(SHOOTING, 3)  # Prioritario, from the assignment
        assert self.notices("serena") == [] and self.notices("pietro") == []  # a new urgency tells nobody
        video, _ = w.passa(p["ilaria"], self.project, video)
        phase, video = self.state()
        assert phase == "montaggio" and executors(video) == {p["serena"].id}
        assert video.target_date == working(SHOOTING, 3) == date(2026, 11, 11)
        assert self.notices("serena") == [("tocca_a_te", f"Tocca a te: {TITLE}, fase In montaggio.")]
        assert Issue.objects.get(pk=self.cover.pk).target_date == video.target_date
        assert "Consegna: 11 novembre 2026, come il video." in self.lines(self.cover)
        assert self.notices("lorenzo") == []  # who follows without a part is not told of the moves
        # A comment of Ottavia: to who executes now, the responsible (she wrote it), who follows the task.
        with mock.patch("plane.app.views.issue.comment.issue_activity"), mock.patch(
            "plane.app.views.issue.comment.model_activity"
        ):
            response = w.as_(p["ottavia"]).post(
                f"{self.project.plane}/issues/{video.id}/comments/",
                {"comment_html": "<p>Ricordati il logo nuovo</p>"},
                format="json",
            )
        assert response.status_code == 201, response.content
        said = ("commento", f"Ottavia ha commentato {TITLE}: «Ricordati il logo nuovo»")
        assert self.notices("serena") == [said, ("tocca_a_te", f"Tocca a te: {TITLE}, fase In montaggio.")]
        assert self.notices("lorenzo") == [said]
        assert self.notices("ottavia") == [] and self.notices("nadia") == []
        # Ilaria was told when Pietro passed the task to Girato, her phase, also if she already had it (10 November):
        # "Scegli editor e urgenza" (pezzo 9). She chose the editor, so the notice closed by itself (Rick, 16 November;
        # test_the_lead_videomaker_is_told_that_girato_is_hers sees it before the choice).
        assert self.notices("ilaria") == []
        mine = w.your_calendar(p["serena"], "2026-11-02", "2026-11-30")["entries"]
        assert [(e["id"], e["day"], e["state"]) for e in mine] == [(str(video.id), "2026-11-11", "")]
        self.everybody_reads()

    # 4. The cover: Tommaso, the reviewers, the client, Fatto

    def cover_done(self):
        w, p = self.w, self.p
        w.go(date(2026, 11, 9))
        cover, _ = w.passa(p["tommaso"], self.project, self.cover)
        phase, cover = self.state(cover)
        assert phase == "revisione_interna" and executors(cover) == {p["tommaso"].id}
        for who in ("bruno", "marta"):
            assert self.notices(who, cover) == [
                ("da_guardare", f"Da guardare: {COVER} è in Revisione interna.")
            ]
        w.look_and_fix(self.project, cover, [p["marta"], p["bruno"]], p["tommaso"])
        assert self.notices("tommaso", cover) == [
            ("nessuna_correzione", f"Hanno guardato tutti, nessuna correzione: {COVER} può andare avanti.")
        ]
        cover, _ = w.passa(p["tommaso"], self.project, cover)
        assert self.state(cover)[0] == "approvazione_cliente"
        cover, _ = w.approval(p["ottavia"], self.project, cover, esito="inviata")
        cover, _ = w.approval(p["ottavia"], self.project, cover, esito="approvata")
        phase, cover = self.state(cover)
        assert phase == "fatto" and cover.completed_at is not None  # a cover approved is done
        assert home_rows(w.home(p["tommaso"]), cover) is None or home_rows(w.home(p["tommaso"]), cover) == "fatte"
        self.everybody_reads()

    # 5. Montaggio, Revisione interna with "Visto", the corrections, the client

    def internal_review(self, corrections=(), round_no=1):
        w, p = self.w, self.p
        video, _ = w.passa(p["serena"], self.project, self.video)
        phase, video = self.state()
        assert phase == "revisione_interna" and executors(video) == {p["serena"].id}  # who corrects
        assert video.target_date == working(w.today(), 2)
        for who in ("bruno", "marta"):
            assert ("da_guardare", f"Da guardare: {TITLE} è in Revisione interna.") in self.notices(who)
            assert home_rows(w.home(p[who]), video)[1:] == ("guardare", "da guardare")
        assert self.sfera_moment(w.admin) == "revisione_interna"
        sheet = w.sheet(p["serena"], self.project, video)
        assert sheet["pass"]["enabled"] is False and sheet["pass"]["reason"] == "Si accende quando hanno guardato tutti"
        assert sheet["pass"]["name"] == "Approvazione cliente"
        assert w.sheet(p["bruno"], self.project, video)["pass"] is None  # only the executor

        first, second = p["marta"], p["bruno"]
        for words, reference in corrections:
            w.reviews(first, self.project, video, azione="correzione", testo=words, riferimento=reference)
        w.reviews(first, self.project, video, azione="visto")
        assert home_rows(w.home(first), video) is None  # after "Visto" the row leaves the reviewer's list
        assert self.notices("serena").count(("correzioni", f"Puoi correggere {TITLE}: 1 correzione.")) == 0
        data = w.reviews(second, self.project, video, azione="visto")
        # The facts of the board card (Sfera): who corrects is the executor, the reviewers who looked are apart.
        card = [i for i in w.sfera(w.admin).json()["issues"] if i["id"] == str(video.id)][0]
        assert card["assignee_ids"] == [str(p["serena"].id)] and card["atlante_review_open"] is True
        assert set(card["atlante_seen_ids"]) == {str(p["bruno"].id), str(p["marta"].id)}
        assert set(card["atlante_reviewer_ids"]) == {str(p["bruno"].id), str(p["marta"].id)}  # "Visto 2 di 2"
        if corrections:
            assert ("correzioni", f"Puoi correggere {TITLE}: {len(corrections)} correzione.") in self.notices("serena")
            asks = w.home(p["serena"])["ti_chiedono"]["rows"]
            assert any(r["kind"] == "correzioni" and r["issue_id"] == str(video.id) for r in asks)
            sheet = w.sheet(p["serena"], self.project, video)
            assert sheet["pass"]["enabled"] is False and sheet["pass"]["reason"] == "Si accende dopo le correzioni"
            for block in data["blocks"]:
                for correction in block["corrections"] if block["current"] else ():
                    assert correction["reference"] in {ref for _, ref in corrections}
                    w.reviews(p["serena"], self.project, video, azione="fatta", correzione=correction["id"], fatta=True)
        else:
            assert (
                "nessuna_correzione",
                f"Hanno guardato tutti, nessuna correzione: {TITLE} può andare avanti.",
            ) in self.notices("serena")
        assert w.sheet(p["serena"], self.project, video)["pass"]["enabled"] is True
        video, _ = w.passa(p["serena"], self.project, video)
        phase, video = self.state()
        assert phase == "approvazione_cliente" and executors(video) == {p["ottavia"].id}
        _, box = w.approval(p["ottavia"], self.project, video)
        assert box["round"] == round_no and box["included"] == 2 and box["client_name"] == CLIENT
        video, box = w.approval(p["ottavia"], self.project, video, esito="inviata")
        assert box["due_on"] == (w.today() + timedelta(days=15)).isoformat()
        self.everybody_reads()
        return video

    def client_changes(self, counts, note, corrections, expected_line, expected_notice, used):
        w, p = self.w, self.p
        video, _ = w.approval(
            p["ottavia"],
            self.project,
            self.video,
            esito="modifiche",
            nota=note,
            conta=counts,
            correzioni=[{"testo": t, "riferimento": r} for t, r in corrections],
        )
        phase, video = self.state()
        assert phase == "montaggio" and video.priority == "high"  # back with the same urgency
        assert executors(video) == {p["serena"].id}
        assert video.target_date == working(w.today(), 3)
        assert expected_line in self.lines()
        assert self.notices("serena") == [("correzioni", expected_notice)]  # and no "Tocca a te" too
        asks = w.home(p["serena"])["ti_chiedono"]["rows"]
        # "Ti chiedono" of the Home: the same sentence as the page Notifiche (control 10 of proposta-notifiche).
        found = [(r["kind"], r["client_actor"], text(r["text"])) for r in asks if r["issue_id"] == str(video.id)]
        assert found[0] == ("correzioni", True, expected_notice)
        assert self.notices("ottavia") == []  # she recorded it
        data = w.reviews(p["serena"], self.project, video)
        assert data["included"] == 2 and data["round"] == used  # the requests that count, so far
        assert data["me"]["can_change_type"] is True
        assert w.reviews(p["ottavia"], self.project, video)["me"]["can_change_type"] is False
        refused = w.reviews_refused(p["ottavia"], self.project, video, azione="cambia", conta=not counts)
        assert refused == "Lo decide chi fa la modifica: Serena."
        if corrections:
            sheet = w.sheet(p["serena"], self.project, video)
            assert sheet["pass"]["enabled"] is False and sheet["pass"]["reason"] == "Si accende dopo le correzioni"
            note_row = home_rows(w.home(p["serena"]), video)
            assert note_row is not None and note_row[1] == "adesso"
            client_block = next(b for b in data["blocks"] if b["kind"] == "cliente" and b["current"])
            for correction in client_block["corrections"]:
                w.reviews(p["serena"], self.project, video, azione="fatta", correzione=correction["id"], fatta=True)
        self.everybody_reads()
        return video

    # 6. Silent consent: the reminder on the twelfth day, the proposal after the fifteenth

    def silent_consent(self, sent):
        w, p = self.w, self.p
        reminder, last = sent + timedelta(days=12), sent + timedelta(days=15)
        assert w.morning(reminder - timedelta(days=1))["reminders"] == 0
        assert w.morning(reminder)["reminders"] == 1
        assert self.notices("ottavia") == [("cliente", f"Oggi va ricordato a {CLIENT}: {TITLE}.")]
        assert (
            f"Giorno del promemoria: va ricordato al cliente. Se non risponde entro il {last.day} novembre 2026, "
            f"dal {last.day + 1} novembre 2026 il lavoro si considera approvato (articolo 9.1)."
        ) in self.lines()
        _, box = w.approval(p["ottavia"], self.project, self.video)
        assert box["reminder_day"] is True and box["days_left"] == 3 and box["to_confirm"] is False
        panel = w.home(p["ottavia"])["approvazioni"]
        assert [r["status"] for r in panel] == ["Dal cliente · restano 3 giorni"]
        self.everybody_reads()

        w.morning(last)
        assert self.notices("ottavia") == []
        panel = w.home(p["ottavia"])["approvazioni"]
        assert [(r["status"], r["tone"]) for r in panel] == [("Dal cliente · scade oggi", "warning")]
        assert w.approval_refused(p["bruno"], self.project, self.video, esito="silenzio_assenso") == (
            "Il cliente ha ancora tempo per rispondere."
        )

        assert w.morning(last + timedelta(days=1))["to_confirm"] == 1
        assert self.notices("ottavia") == [("cliente", f"Silenzio-assenso da confermare: {TITLE}.")]
        assert self.notices("bruno") == []
        phase, _ = self.state()
        assert phase == "approvazione_cliente"  # Atlante never approves by itself (22 October)
        panel = w.home(p["ottavia"])["approvazioni"]
        assert [(r["status"], r["tone"]) for r in panel] == [("Silenzio-assenso da confermare", "warning")]
        assert w.morning(last + timedelta(days=2))["to_confirm"] == 0  # told once
        self.everybody_reads()

        w.go(date(2026, 11, 30))
        video, box = w.approval(p["bruno"], self.project, self.video, esito="silenzio_assenso")
        phase, video = self.state()
        assert phase == "pubblicazione" and executors(video) == {p["bruno"].id}
        assert video.target_date == PUBLICATION
        assert box["status"] == "approvata_auto"
        assert (
            "Approvata per silenzio-assenso: sono passati 15 giorni dall'invio senza risposta del cliente (articolo "
            "9.1 delle Condizioni Generali). Confermata da Bruno. La task passa alla fase Schedulato o pubblicato."
        ) in self.lines()
        assert self.notices("ottavia") == []  # confirmed by a person: nothing to tell
        assert self.sfera_moment(w.admin) == "da_pubblicare"
        self.everybody_reads()

    # 7. Fatto: "Passa a Fatto", Annulla, the board

    def close(self):
        w, p = self.w, self.p
        w.go(PUBLICATION)
        assert w.sheet(p["bruno"], self.project, self.video)["pass"] == {
            "state_id": str(self.project.states["fatto"].id),
            "name": "Fatto",
            "enabled": True,
            "reason": None,
            "closes": True,
        }
        video, sheet = w.passa(p["bruno"], self.project, self.video)
        phase, video = self.state()
        assert phase == "fatto" and video.completed_at is not None
        closing = sheet["closing"]
        assert closing["in_order"] is True and closing["skipped"] == [] and closing["subtasks"] == 0
        assert closing["code"] == f"ORSV-{video.sequence_id}"
        assert self.lines()[-1] == "ha chiuso la task, da Schedulato o pubblicato."
        assert home_rows(w.home(p["bruno"]), video) == "fatte"
        done = w.your_work(p["bruno"])["done"]
        assert row(done["rows"], video) is not None
        assert self.notices("lorenzo") == [("chiusa", f"Bruno ha chiuso {TITLE}.")]
        assert self.notices("nadia") == []
        dec = w.project_calendar(p["ottavia"], self.project, "2026-12-01", "2026-12-31").data["entries"]
        assert [(e["id"], e["state"]) for e in dec] == [(str(video.id), "fatta")]
        assert self.sfera_moment(w.admin) == "fatto"
        releases = w.sfera_calendar(p["lorenzo"], "2026-12-01", "2026-12-31").data["entries"]
        assert [(e["id"], e["day"], e["state"]) for e in releases] == [(str(video.id), "2026-12-18", "fatta")]
        assert w.sfera_calendar(p["bruno"], "2026-12-01", "2026-12-31").status_code == 403
        # Control 9 of the closing: it counts at once among the done ones, and no more after Annulla.
        card = self.card(p["ottavia"])
        assert (card["done"], card["total"], card["month"]) == (1, 1, "dicembre")
        before = w.your_work(p["bruno"])["done"]["count"]

        # Annulla: the board puts it back where it was, the same person within the time of the notice.
        video = w.move(p["bruno"], self.project, video, "pubblicazione")
        phase, video = self.state()
        assert phase == "pubblicazione" and executors(video) == {p["bruno"].id}
        assert video.target_date == PUBLICATION and video.completed_at is None
        assert home_rows(w.home(p["bruno"]), video) == ("oggi", "adesso", "")
        assert self.notices("lorenzo") == []  # the notice of the closing is taken back
        assert self.sfera_moment(w.admin) == "da_pubblicare"
        assert (self.card(p["ottavia"])["done"], self.card(p["ottavia"])["total"]) == (0, 1)
        assert w.your_work(p["bruno"])["done"]["count"] == before - 1
        assert "ha riaperto la task: torna nella fase Schedulato o pubblicato." == self.lines()[-1]

        # Closed again, dragged on Fatto in the board.
        w.go(PUBLICATION, 11)
        video = w.move(p["bruno"], self.project, video, "fatto")
        assert self.state()[0] == "fatto"
        assert self.lines()[-1] == "ha chiuso la task, da Schedulato o pubblicato."
        assert self.notices("lorenzo") == [("chiusa", f"Bruno ha chiuso {TITLE}.")]
        assert self.card(p["ottavia"])["done"] == 1
        board = {i["id"]: i for i in w.board(p["bruno"])["issues"]}
        assert (board[str(video.id)]["atlante_part"], board[str(video.id)]["atlante_moment"]) == ("fatta", "fatto")
        assert w.notice_count(p["lorenzo"]) == {"tutte": 1, "menzioni": 0}


@pytest.fixture
def path(team):
    with frozen(MONDAY) as clock:
        yield VideoPath(team, clock)


def run_until(path, step):
    """The path up to (and with) `step`."""
    steps = ["create", "script", "shoot", "cover", "review1", "changes1", "review2", "changes2", "review3"]
    path.create()
    if step == "create":
        return
    path.script_to_client()
    if step == "script":
        return
    path.shoot_and_choose()
    if step == "shoot":
        return
    path.cover_done()
    if step == "cover":
        return
    path.internal_review(corrections=[("Logo più grande nel finale", "0:41")], round_no=1)
    if step == "review1":
        return
    path.w.go(date(2026, 11, 10))
    path.client_changes(
        True,
        "Più gelato",
        [("Gelato più grande nel finale", "0:30")],
        "Il cliente ha chiesto modifiche: «Più gelato», registrato da Ottavia. Comincia il giro di revisione 1 di 2 "
        "inclusi. Le correzioni sono 1. La task torna alla fase In montaggio con la stessa urgenza.",
        f"{CLIENT} ha chiesto modifiche su {TITLE}: giro di revisione 1 di 2 inclusi.",
        1,
    )
    if step == "changes1":
        return
    path.internal_review(round_no=2)
    if step == "review2":
        return
    path.w.go(date(2026, 11, 11))
    path.client_changes(
        False,
        "Una virgola nel sottotitolo",
        [],
        "Il cliente ha chiesto modifiche: «Una virgola nel sottotitolo», registrato da Ottavia. Micro correzione: il "
        "giro non conta. La task torna alla fase In montaggio con la stessa urgenza.",
        f"{CLIENT} ha chiesto modifiche su {TITLE}: micro correzione.",
        1,
    )
    if step == "changes2":
        return
    path.internal_review(round_no=2)
    assert step == "review3" and steps


@pytest.mark.django_db
def test_video_from_the_template_to_fatto(path):
    run_until(path, "review3")
    w = path.w
    w.go(date(2026, 11, 12))
    path.client_changes(
        True,
        "Musica diversa",
        [],
        # The second request that counts (the micro fix did not): the second of the two rounds of the contract, not
        # yet a paid one (Rick, 10 November). The paid round is in the Post path and in test_revisioni.py.
        "Il cliente ha chiesto modifiche: «Musica diversa», registrato da Ottavia. Comincia il giro di revisione 2 di "
        "2 inclusi. La task torna alla fase In montaggio con la stessa urgenza.",
        f"{CLIENT} ha chiesto modifiche su {TITLE}: giro di revisione 2 di 2 inclusi.",
        2,
    )
    data = w.reviews(path.p["serena"], path.project, path.video)
    assert data["extra"] is False and data["round"] == 2
    path.internal_review(round_no=3)
    # The third file is at the client's and the two rounds are used: the next request would be paid.
    _, box = w.approval(path.p["ottavia"], path.project, path.video)
    assert (box["round"], box["used"], box["included"]) == (3, 2, 2)
    path.silent_consent(date(2026, 11, 12))
    path.close()


def plane_writes_the_move(issue, actor):
    """Plane's line of the history for the phase the task is in now, written afterwards by its worker; then the hook
    Plane's task calls with the lines it has written."""
    line = IssueActivity.objects.create(
        issue=issue,
        project_id=issue.project_id,
        workspace_id=issue.workspace_id,
        actor=actor,
        verb="updated",
        field="state",
        new_value=issue.state.name,
        new_identifier=issue.state_id,
        comment="updated the state to",
    )
    closing.lines_after_the_move([line])
    return line


def history_order(issue):
    return list(IssueActivity.objects.filter(issue=issue).order_by("created_at").values_list("field", "comment"))


@pytest.mark.django_db
def test_annullato_takes_the_task_out_of_everybody_s_work(path):
    """The way of Annullato: Ottavia cancels a second reel from Script. It leaves the Home, Il tuo lavoro, the
    calendars and the Sfera ("Annullato non si vede", regole_sfera), and the progress does not count it."""
    path.create()
    w, p = path.w, path.p
    other = w.new_task(p["bruno"], path.project, "Reel gelato al limone", priority="medium")
    w.choices(p["bruno"], path.project, other, pubblicazione=PUBLICATION.isoformat())
    assert path.card(p["ottavia"])["total"] == 4  # two videos and their covers
    other = w.move(p["ottavia"], path.project, other, "annullato")
    assert path.state(other)[0] == "annullato" and other.completed_at is None
    assert home_rows(w.home(p["bruno"]), other) is None
    assert row(w.your_work(p["bruno"])["rows"], other) is None
    assert row(w.your_work(p["bruno"])["done"]["rows"], other) is None  # cancelled is not "done"
    assert path.sfera_moment(w.admin, other) is None
    dec = w.project_calendar(p["ottavia"], path.project, "2026-12-01", "2026-12-31").data["entries"]
    assert str(other.id) not in {e["id"] for e in dec}
    # Rick, 10 November: the cover of a cancelled video is cancelled too, with a line in the history of both.
    (cover,) = Issue.objects.filter(parent=other)
    assert cover.state.group == "cancelled" and cover.completed_at is None
    code, cover_code = f"ORSV-{other.sequence_id}", f"ORSV-{cover.sequence_id}"
    assert path.lines(other)[-1] == f"ha annullato anche la copertina {cover_code}, insieme al video."
    assert path.lines(cover)[-1] == f"ha annullato il video {code}: anche questa copertina è annullata."
    assert row(w.your_work(p["tommaso"])["rows"], cover) is None  # the graphic designer has it no more
    # Plane writes its "ha impostato la fase su Annullato" a moment later, from its worker: the line of the cover
    # takes its place after it, first the move and then its consequence (test of 10 November).
    plane_line = plane_writes_the_move(other, p["ottavia"])
    assert history_order(other)[-2:] == [("state", "updated the state to"), ("atlante_task", path.lines(other)[-1])]
    assert closing.lines_after_the_move([plane_line]) == 0  # once
    assert path.card(p["ottavia"])["total"] == 2  # the first video and its cover
    # From Annullato back to Script is not "riaprire" (pezzo 7, scelta 3): no line of the reopening.
    other = w.move(p["ottavia"], path.project, other, "script")
    assert not any(line.startswith("ha riaperto") for line in path.lines(other))
    # The cover stays cancelled, and the history of the video says so (Rick, 10 November, second round).
    assert Issue.objects.get(pk=cover.pk).state.group == "cancelled"
    assert f"La copertina {cover_code} resta annullata: riportala a mano se serve." in path.lines(other)
    plane_writes_the_move(other, p["ottavia"])
    assert history_order(other)[-1] == (
        "atlante_phase",
        f"La copertina {cover_code} resta annullata: riportala a mano se serve.",
    )
    assert history_order(other)[-2] == ("state", "updated the state to")
    assert row(w.your_work(p["bruno"])["rows"], other)["part"] == "adesso"


@pytest.mark.django_db
def test_the_lead_videomaker_is_told_that_girato_is_hers(path):
    """docs/proposta-notifiche.md, "Chi riceve cosa": "Tocca a te" when the task enters a phase that is yours.
    Ilaria shoots with Pietro (Da girare is of both); Pietro uploads and passes to Girato, Ilaria's phase, where she
    chooses editor and urgency (specifica 08, section 4): she is told, also if she already had the task."""
    run_until(path, "script")
    path.w.go(SHOOTING)
    path.w.passa(path.p["pietro"], path.project, path.video)
    # The notice of Girato is "Scegli editor e urgenza", among the "Tocca a te" (docs/proposta-bacheca-di-reparto.md).
    assert ("tocca_a_te", f"Scegli editor e urgenza: {TITLE}, fase Girato.") in path.notices("ilaria")


@pytest.mark.django_db
def test_the_client_s_delivery_counts_from_the_sending(path):
    """Decision of 22 October (docs/decisioni.md, line 67) and specifica 13, "Decisioni dopo l'assaggio F": the 15
    days start when someone presses "Inviato al cliente", the day of sending does not count. The script enters
    Approvazione script on Monday 2 and is sent on Thursday 5: the client has until Friday 20, and the Consegna of
    the phase moves there from Tuesday 17. On Wednesday 18 the task is not "in ritardo" in Ottavia's Home."""
    path.create()
    w, p = path.w, path.p
    w.passa(p["bruno"], path.project, path.video)
    w.go(date(2026, 11, 5))
    _, box = w.approval(p["ottavia"], path.project, path.video, esito="inviata")
    assert box["due_on"] == "2026-11-20"
    w.go(date(2026, 11, 18))
    assert home_rows(w.home(p["ottavia"]), path.video)[0] != "ritardo"
    assert Issue.objects.get(pk=path.video.pk).target_date == date(2026, 11, 20)
    assert path.lines()[-1] == (
        "Inviato al cliente da Ottavia: ha tempo fino al 20 novembre 2026 compreso per rispondere. "
        "La consegna passa al 20 novembre 2026: i 15 giorni contano dall'invio."
    )


@pytest.mark.django_db
def test_the_cover_is_not_coming_to_who_publishes(path):
    """regole_home, "Il tuo lavoro": "in arrivo" is a task still of someone else with a later phase of your role.
    A cover is approved and goes to Fatto (approvals.py, specifica 08 section 6): it never reaches "Schedulato o
    pubblicato". Bruno, social media manager, does not see the cover of the reel as coming to him, in his list or in
    his calendar."""
    path.create()
    w, p = path.w, path.p
    assert row(w.your_work(p["bruno"])["rows"], path.cover) is None
    entries = w.your_calendar(p["bruno"], "2026-11-02", "2026-11-30")["entries"]
    assert str(path.cover.id) not in {e["id"] for e in entries}


@pytest.mark.django_db
def test_the_round_has_the_same_number_everywhere(path):
    """After the first full round asked by the client every place says the same number, 1 (Rick, 10 November: a
    round is a request for changes): the Storico "Comincia il giro di revisione 1 di 2", the notice "giro di
    revisione 1 di 2 inclusi" (both checked in the path), the Revisioni section, the facts of the card ("Giro 1 di 2") and the
    orange note of the Home and of Il tuo lavoro. Before, the note said "giro 1" and all the others "giro 2"."""
    run_until(path, "changes1")
    w, p = path.w, path.p
    note = row(w.your_work(p["serena"])["rows"], path.video)["note"]
    assert note == "correzioni del cliente, giro 1"
    assert home_rows(w.home(p["serena"]), path.video)[2] == note
    data = w.reviews(p["serena"], path.project, path.video)
    assert (data["round"], data["included"], data["extra"]) == (1, 2, False)
    client_block = next(b for b in data["blocks"] if b["kind"] == "cliente")
    assert (client_block["round"], client_block["change"]) == (1, "giro di revisione, file _2")
    card = [i for i in w.sfera(w.admin).json()["issues"] if i["id"] == str(path.video.id)][0]
    assert (card["atlante_rounds_used"], card["atlante_rounds_included"]) == (1, 2)
    # The internal review of the new file is the one of round 1; the first one was of the first version.
    path.w.passa(p["serena"], path.project, path.video)
    blocks = [b for b in w.reviews(p["serena"], path.project, path.video)["blocks"] if b["kind"] == "interna"]
    assert sorted(b["round"] for b in blocks) == [0, 1]


@pytest.mark.django_db
def test_a_new_task_is_standard_from_every_way(path):
    """docs/decisioni.md, 27 October: "Le task nuove nascono con l'urgenza Standard (7 giorni lavorativi
    dall'assegnazione)". The window "Nuova task" sends it (packages/constants/src/issue/modal.ts); a task made
    from Plane's address without the urgency (a day of the calendars, the public API) gets it from the server.
    "Nessuna urgenza" chosen on purpose stays."""
    path.create()
    other = path.w.new_task(path.p["bruno"], path.project, "Reel gelato alla nocciola")
    assert other.priority == "medium"
    assert other.target_date is not None
    without = path.w.new_task(path.p["bruno"], path.project, "Reel gelato al limone", priority="none")
    assert without.priority == "none"
