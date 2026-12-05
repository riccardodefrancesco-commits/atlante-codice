# Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Revisore delle regole, giro di fine 0.5 (23 November 2026), parte B: one path for every template, from the
creation of the task to Fatto, and at every step the same look at the six places of specifica 12 ("I due revisori",
punto a): Home, Il tuo lavoro (the page that took the place of "Oggi": list, board, calendar), the calendar of the
project, the Sfera di cristallo (board and calendar), Notifiche and the Storico. Then Fatto, the reopening and Fatto
again.

The expectations are written here from the documents, not read from project_templates.py: who does each phase
(specifica 08, sections 3-8, and docs/decisioni.md), the moment of each phase (docs/proposta-bacheca-di-reparto.md,
"Fasi e momenti: la legenda"), what Il tuo lavoro shows (design-system/sorgenti/regole_home.py, "Il tuo lavoro":
adesso, da guardare, in arrivo, fatta), what the Home shows ("L'elenco Da fare": in ritardo or due by Friday, the
reviewers who have not looked yet), who is told what (docs/proposta-notifiche.md, "Chi riceve cosa", with the
decisions of 10 and 16 November). Only invented people and clients. Where Atlante does not follow a rule the check
is a test of its own, marked xfail(strict=True)."""

from datetime import date, timedelta

import pytest

from plane.atlante.tests.percorsi import World, executors, frozen, home_rows, phase_key, row, working
from plane.db.models import Issue

MONDAY = date(2026, 11, 2)
SHOOTING = date(2026, 11, 25)
PUBLICATION = date(2026, 12, 18)

# Who does each phase: a person of the invented agency below, by the role written in the documents.
#   acc: the Account of the project, responsible of the tasks (the client's phases are theirs until the portal)
#   smm: social media manager; lead: lead videomaker; vm: videomaker; ed: editor chosen on the task in Girato
#   gr: graphic designer; dev: web developer; cp: copy; pm: project manager; rev: the reviewer (Revisione interna)
# In Revisione interna the executor is who corrects: the people of the phase the work comes from (28 October).
VIDEO_TAIL = [
    ("approvazione_script", ["acc"], "dal_cliente"),
    ("da_girare", ["vm"], "in_lavorazione"),
    ("girato", ["lead"], "in_lavorazione"),
    ("montaggio", ["ed"], "in_lavorazione"),
    ("revisione_interna", ["ed"], "revisione_interna"),
    ("approvazione_cliente", ["acc"], "dal_cliente"),
    ("pubblicazione", ["smm"], "da_pubblicare"),
]
PATHS = {
    "video": [("script", ["smm"], "da_iniziare"), *VIDEO_TAIL],
    "youtube": [("preproduzione", ["lead"], "da_iniziare"), ("script", ["smm"], "in_lavorazione"), *VIDEO_TAIL],
    "post": [
        ("struttura", ["smm"], "da_iniziare"),
        ("approvazione_struttura", ["acc"], "dal_cliente"),
        ("grafica", ["gr"], "in_lavorazione"),
        ("revisione_interna", ["gr"], "revisione_interna"),
        ("approvazione_cliente", ["acc"], "dal_cliente"),
        ("pubblicazione", ["smm"], "da_pubblicare"),
    ],
    "sito": [
        ("analisi", ["acc"], "da_iniziare"),
        # Graphic designer and copy together (Rick, 23 November).
        ("design_copy", ["gr", "cp"], "in_lavorazione"),
        ("presentazione", ["acc"], "dal_cliente"),
        ("raccolta_tecnica", ["acc"], "in_lavorazione"),
        ("ambiente", ["dev"], "in_lavorazione"),
        ("produzione", ["dev"], "in_lavorazione"),
        ("revisione_interna", ["dev"], "revisione_interna"),
        ("approvazione_cliente", ["acc"], "dal_cliente"),
        ("messa_online", ["dev"], "in_lavorazione"),
        ("controllo_bug", ["dev"], "in_lavorazione"),
    ],
    "brand": [
        ("brief", ["acc"], "da_iniziare"),
        ("analisi", ["gr"], "in_lavorazione"),
        ("ok_analisi", ["acc"], "dal_cliente"),
        ("direzione", ["gr"], "in_lavorazione"),
        ("ok_direzione", ["acc"], "dal_cliente"),
        ("logo", ["gr"], "in_lavorazione"),
        ("ok_logo", ["acc"], "dal_cliente"),
        ("coordinata", ["gr"], "in_lavorazione"),
        ("ok_coordinata", ["acc"], "dal_cliente"),
        ("asset", ["gr"], "in_lavorazione"),
        ("ok_asset", ["acc"], "dal_cliente"),
        ("manual", ["gr"], "in_lavorazione"),
        ("approvazione_cliente", ["acc"], "dal_cliente"),
    ],
    "grafica": [
        ("informazioni", ["acc"], "da_iniziare"),
        ("direzione", ["gr"], "in_lavorazione"),
        ("ok_direzione", ["acc"], "dal_cliente"),
        ("produzione", ["gr"], "in_lavorazione"),
        ("revisione_interna", ["gr"], "revisione_interna"),
        ("approvazione_cliente", ["acc"], "dal_cliente"),
        ("consegna", ["acc"], "in_lavorazione"),
    ],
    "adv": [
        ("informazioni", ["acc"], "da_iniziare"),
        ("strategia", ["smm"], "in_lavorazione"),
        ("ok_strategia", ["acc"], "dal_cliente"),
        ("creativita", ["gr"], "in_lavorazione"),
        ("revisione_interna", ["gr"], "revisione_interna"),
        ("approvazione_cliente", ["acc"], "dal_cliente"),
        ("campagna", ["smm"], "in_lavorazione"),
    ],
    "onboarding": [
        ("benvenuto", ["acc"], "da_iniziare"),
        ("questionario", ["acc"], "in_lavorazione"),
        ("materiali", ["acc"], "in_lavorazione"),
        ("avvio", ["pm"], "in_lavorazione"),
        ("piano", ["smm"], "in_lavorazione"),
        ("approvazione_cliente", ["acc"], "dal_cliente"),
    ],
}
# The cover of a video (specifica 08, section 6): Copertina in grafica, Revisione interna, the client, Approvata.
COVER_PATH = [
    ("grafica_copertina", ["gr"], "in_lavorazione"),
    ("revisione_interna", ["gr"], "revisione_interna"),
    ("approvazione_cliente", ["acc"], "dal_cliente"),
]
# The client's phases that need the explicit yes (decision of 20 October; specifica 08, section 2).
CONSENT = {
    ("sito", "presentazione"),
    ("sito", "approvazione_cliente"),
    ("adv", "ok_strategia"),
    ("onboarding", "approvazione_cliente"),
} | {("brand", key) for key, _, _ in PATHS["brand"] if key.startswith("ok_") or key == "approvazione_cliente"}
CLIENT_PHASES = {key for path in PATHS.values() for key, _, moment in path if moment == "dal_cliente"}
# The roles of the project for each template (the people of the role in brackets).
ROLES = {
    "video": {"social_media_manager": "smm", "lead_videomaker": "lead", "videomaker": "vm", "grafico": "gr"},
    "youtube": {"social_media_manager": "smm", "lead_videomaker": "lead", "videomaker": "vm", "grafico": "gr"},
    "post": {"social_media_manager": "smm", "grafico": "gr"},
    "sito": {"grafico": "gr", "sviluppatore": "dev", "copy": "cp"},
    "brand": {"grafico": "gr"},
    "grafica": {"grafico": "gr"},
    "adv": {"social_media_manager": "smm", "grafico": "gr"},
    "onboarding": {"social_media_manager": "smm"},
}
TITLES = {
    "video": "Reel castagne al forno",
    "youtube": "Puntata sul forno a legna",
    "post": "Carosello ricette d'autunno",
    "sito": "Sito del panificio",
    "brand": "Marchio del panificio",
    "grafica": "Locandina festa del pane",
    "adv": "Campagna panettoni",
    "onboarding": "Benvenuto al panificio",
}
CODES = {
    "video": "PNFV",
    "youtube": "PNFY",
    "post": "PNFP",
    "sito": "PNFS",
    "brand": "PNFB",
    "grafica": "PNFG",
    "adv": "PNFA",
    "onboarding": "PNFO",
}


def friday_of(day):
    return day - timedelta(days=day.weekday()) + timedelta(days=4)


class Walker:
    """The invented bakery and one task of `template`, walked from its first phase to Fatto."""

    def __init__(self, team, clock, template):
        self.template = template
        self.w = w = World(team, clock)
        handles = ("acc", "smm", "lead", "vm", "ed", "gr", "dev", "cp", "pm", "rev", "out")
        names = ("Arianna", "Bianca", "Cosimo", "Dario", "Ester", "Fulvio", "Gemma", "Ilario", "Lia", "Mirco", "Nora")
        self.p = {handle: w.person(f"{handle}-{template}", name) for handle, name in zip(handles, names)}
        p = self.p
        self.client = w.client("Panificio Sole", "PNSL", 2)
        roles = {role: [p[handle]] for role, handle in ROLES[template].items()}
        roles["revisore_interno"] = [p["rev"]]
        roles["project_manager"] = [p["pm"]]
        members = [p[h] for h in ("acc", "smm", "lead", "vm", "ed", "gr", "dev", "cp", "pm", "rev")]
        self.project = w.project(
            template, f"Panificio Sole - {template}", CODES[template], p["acc"], members, roles, self.client
        )
        self.team = members
        self.seen_lines = 0
        self.editor_chosen = False

    # What every step checks

    def people_of(self, labels):
        return [self.p[label] for label in labels]

    def expected_part(self, path, index, person, task, after_review=False):
        """What Il tuo lavoro of `person` shows for the task at step `index` of `path` (regole_home, "Il tuo
        lavoro")."""
        key, labels, _ = path[index]
        if person in self.people_of(labels):
            return "adesso"
        if key == "revisione_interna" and person == self.p["rev"] and not after_review:
            return "guardare"
        later = [labels for later_key, labels, _ in path[index + 1 :] if later_key != "revisione_interna"]
        if not self.editor_chosen:
            # The editor is chosen on the task in Girato: before that nobody is the editor of this video.
            later = [labels for labels in later if labels != ["ed"]]
        if any(person in self.people_of(labels) for labels in later):
            return "arrivo"
        return None

    def look(self, path, index, task, mover=None, told=True, after_review=False, kept=()):
        """The six places, for the task at step `index` of `path`."""
        w, p = self.w, self.p
        key, labels, moment = path[index]
        task = Issue.objects.get(pk=task.pk)
        people = self.people_of(labels)
        where = f"{self.template}/{key}"
        assert phase_key(self.project, task) == key, where
        assert executors(task) == {person.id for person in people}, where
        today = w.today()
        due = task.target_date
        assert due is not None, f"{where}: a task in a phase with a delivery has its Consegna"
        # Il tuo lavoro: list and board, for every person of the project.
        board_cards = {}
        for person in self.team:
            expected = self.expected_part(path, index, person, task, after_review)
            found = row(w.your_work(person)["rows"], task)
            assert (found["part"] if found else None) == expected, (where, person.first_name, found and found["part"])
            if expected in ("adesso", "guardare"):
                board_cards.setdefault(person.id, w.board(person)["issues"])
                card = row(board_cards[person.id], task)
                assert card is not None and card["atlante_moment"] == moment, (where, person.first_name)
        # The calendar of Il tuo lavoro and the Home of who has the task now.
        first, last = (min(due, today) - timedelta(days=3)).isoformat(), (due + timedelta(days=3)).isoformat()
        friday = friday_of(today)
        for person in people:
            entries = w.your_calendar(person, first, last)["entries"]
            mine = [(e["day"], e["state"]) for e in entries if e["id"] == str(task.id)]
            place = home_rows(w.home(person), task)
            if person in kept:
                # Decision of 29 October (pezzo 2, choice 1): a task finished today stays in "Fatte oggi" until
                # tomorrow, also when the next phase is again of the same person (who corrects in Revisione interna).
                assert mine == [(today.isoformat(), "fatta")], (where, person.first_name, mine)
                assert place == "fatte", (where, person.first_name, place)
                continue
            assert mine == [(due.isoformat(), "rit" if due < today else "")], (where, person.first_name, mine)
            # Due by Friday, or the next working day (on a Friday the group is "Lunedì 2": regole_home, check 4).
            if due <= friday or due == working(today, 1):
                bucket = (
                    "ritardo"
                    if due < today
                    else "oggi"
                    if due == today
                    else "domani"
                    if due == working(today, 1)
                    else "settimana"
                )
                assert place is not None and place[:2] == (bucket, "adesso"), (where, person.first_name, place)
            else:
                assert place is None, (where, person.first_name, place)
        if key == "revisione_interna" and not after_review:
            place = home_rows(w.home(p["rev"]), task)
            assert place is not None and place[1:] == ("guardare", "da guardare"), (where, place)
        # The calendar of the project (Consegna) and the Sfera, board and calendar, seen by who coordinates.
        entries = w.project_calendar(p["acc"], self.project, first, last, "consegna").data["entries"]
        late = "rit" if due < today else ""
        assert [(e["day"], e["state"]) for e in entries if e["id"] == str(task.id)] == [(due.isoformat(), late)], where
        sfera = w.sfera(p["pm"])
        assert sfera.status_code == 200, where
        card = row(sfera.json()["issues"], task)
        assert card is not None and card["atlante_moment"] == moment, (where, card and card["atlante_moment"])
        entries = w.sfera_calendar(w.admin, first, last, "consegna").data["entries"]
        assert [e["day"] for e in entries if e["id"] == str(task.id)] == [due.isoformat()], where
        # Notifiche: who has the phase now is told, but not who moved it; in Revisione interna who corrects waits,
        # the reviewers are told; in Girato the notice is "Scegli editor e urgenza" (16 November).
        name = self.project.states[key].name
        for person in people:
            got = w.notices(person, task)
            if key == "revisione_interna" or not told or (mover is not None and person.id == mover.id):
                assert [kind for kind, _ in got if kind == "tocca_a_te"] == [], (where, person.first_name, got)
            elif key == "girato":
                assert ("tocca_a_te", f"Scegli editor e urgenza: {task.name}, fase {name}.") in got, (where, got)
            else:
                assert ("tocca_a_te", f"Tocca a te: {task.name}, fase {name}.") in got, (where, person.first_name, got)
        if key == "revisione_interna" and not after_review and told:
            assert ("da_guardare", f"Da guardare: {task.name} è in Revisione interna.") in w.notices(p["rev"], task)
        # The Storico: the move is written, with the name of the phase.
        lines = [line for _, line in w.history(p["acc"], self.project, task)]
        new = lines[self.seen_lines :]
        if not after_review and told:  # a walk that starts again in the middle has no new move to read
            assert any(name in line for line in new), (where, new)
        self.seen_lines = len(lines)
        # Somebody of the workspace outside the project sees nothing and is told nothing.
        out = p["out"]
        assert row(w.your_work(out)["rows"], task) is None and home_rows(w.home(out), task) is None
        assert w.notices(out) == [] and w.sfera(out).status_code == 403
        assert w.project_calendar(out, self.project, first, last, "consegna").status_code in (403, 404)
        w.read_all(*self.team)
        return task

    # Moving on

    def forward(self, path, index, task):
        """The task leaves step `index`: who has it presses "Passa a" (or "ho finito", the same); the client's OK is
        sent and approved; in Revisione interna the reviewer looks first; in Girato the lead videomaker chooses the
        editor. Returns (task, who moved it)."""
        w, p = self.w, self.p
        key, labels, _ = path[index]
        by = self.people_of(labels)[0]
        if key in CLIENT_PHASES:
            _, box = w.approval(by, self.project, task, esito="inviata")
            assert box["consent"] is ((self.template, key) in CONSENT), (self.template, key)
            w.approval(by, self.project, task, esito="approvata")
            return Issue.objects.get(pk=task.pk), by
        if key == "revisione_interna":
            w.reviews(p["rev"], self.project, task, azione="visto")
            nothing = f"Hanno guardato tutti, nessuna correzione: {task.name} può andare avanti."
            assert ("nessuna_correzione", nothing) in w.notices(by, task)
            self.look(path, index, task, told=False, after_review=True)
        if key == "girato":
            w.choices(by, self.project, task, editor=[str(p["ed"].id)])
            self.editor_chosen = True
            assert w.notices(by, task) == []  # "Scegli editor e urgenza" closes by itself (16 November)
        task, _ = w.passa(by, self.project, task)
        return task, by

    def walk(self, path, task, mover, told_first=True, start=0, kept_first=None):
        for index in range(start, len(path)):
            before = self.people_of(path[index - 1][1]) if index else []
            kept = [person for person in self.people_of(path[index][1]) if person in before]
            if index == start and kept_first is not None:
                kept = kept_first
            task = self.look(path, index, task, mover=mover, told=told_first or index > start, kept=kept)
            self.w.go(working(self.w.today(), 1))
            task, mover = self.forward(path, index, task)
        return task, mover

    def done(self, task, mover, last_phase):
        """Fatto: the task is done for who closed it, the Sfera and the calendar of the project say so, the list of
        projects counts it; reopened, it is back where it was; closed again."""
        w, p = self.w, self.p
        task = Issue.objects.get(pk=task.pk)
        assert phase_key(self.project, task) == "fatto" and task.completed_at is not None
        name = self.project.states[last_phase].name
        lines = [line for _, line in w.history(p["acc"], self.project, task)]
        assert lines[-1].startswith(f"ha chiuso la task, da {name}"), lines[-1]
        assert home_rows(w.home(mover), task) == "fatte"
        assert row(w.your_work(mover)["done"]["rows"], task) is not None
        card = row(w.sfera(p["pm"]).json()["issues"], task)
        assert card["atlante_moment"] == "fatto"
        day = task.target_date
        entries = w.project_calendar(p["acc"], self.project, day.isoformat(), day.isoformat(), "consegna").data
        assert [(e["id"], e["state"]) for e in entries["entries"] if e["id"] == str(task.id)] == [
            (str(task.id), "fatta")
        ]
        # Elenco progetti: a project "a termine" counts the whole project; a continuous one the deliveries of the month
        # (proposta-elenco-progetti, line 23), and this task is due in December: not counted in November.
        cards = {c["id"]: c for c in w.projects_list(p["acc"])["progetti"]}
        ends = self.template in ("brand", "sito", "grafica", "onboarding")
        counted = ends or task.target_date.month == w.today().month
        assert cards[str(self.project.id)]["done"] >= (1 if counted else 0)
        done_before = cards[str(self.project.id)]["done"]
        assert w.notices(p["out"]) == []
        # Reopened by moving it back (the menu Fase, the board, Annulla of the notice): the same phase and person.
        task = w.move(mover, self.project, task, last_phase)
        assert phase_key(self.project, task) == last_phase and task.completed_at is None
        lines = [line for _, line in w.history(p["acc"], self.project, task)]
        assert lines[-1] == f"ha riaperto la task: torna nella fase {name}.", lines[-1]
        assert row(w.sfera(p["pm"]).json()["issues"], task)["atlante_moment"] != "fatto"
        cards = {c["id"]: c for c in w.projects_list(p["acc"])["progetti"]}
        assert cards[str(self.project.id)]["done"] == done_before - (1 if counted else 0)
        # Closed again, dragged on Fatto.
        task = w.move(mover, self.project, task, "fatto")
        assert task.completed_at is not None
        cards = {c["id"]: c for c in w.projects_list(p["acc"])["progetti"]}
        assert cards[str(self.project.id)]["done"] == done_before
        return task


@pytest.mark.django_db
@pytest.mark.parametrize("template", ["video", "youtube", "post", "sito", "brand", "grafica", "adv", "onboarding"])
def test_every_template_from_the_first_phase_to_fatto_seen_everywhere(team, template):
    with frozen(MONDAY) as clock:
        walker = Walker(team, clock, template)
        w, p = walker.w, walker.p
        path = PATHS[template]
        first = path[0][1][0]
        creator = p[first]
        task = w.new_task(creator, walker.project, TITLES[template], priority="medium")
        data = {"pubblicazione": PUBLICATION.isoformat()}
        if template in ("video", "youtube"):
            data["riprese"] = SHOOTING.isoformat()
        w.choices(creator, walker.project, task, **data)
        cover = Issue.objects.filter(parent=task).first()
        if template in ("video", "youtube"):
            # The cover is born with the video, for the graphic designer (request 36), with the same delivery.
            assert cover is not None and executors(cover) == {p["gr"].id}
            assert cover.target_date == Issue.objects.get(pk=task.pk).target_date
        else:
            assert cover is None
        task, mover = walker.walk(path, task, creator)
        walker.done(task, mover, path[-1][0])
        if cover is not None:
            walker.seen_lines = 0
            # Its "Tocca a te" came at the creation and was read: the walk starts without it.
            cover, cover_mover = walker.walk(COVER_PATH, cover, None, told_first=False)
            walker.done(cover, cover_mover, COVER_PATH[-1][0])


@pytest.mark.django_db
def test_a_cover_at_the_client_is_not_coming_to_who_publishes(team):
    """regole_home, "Il tuo lavoro": "in arrivo" is a task still of someone else with a later phase of your role.
    Specifica 08, section 6, and the fix of 10 November (point 6 of the rules reviewer): a cover ends with the
    client's approval and goes to Fatto, it never reaches "Schedulato o pubblicato". While the cover is in Copertina
    in grafica and in Revisione interna the social media manager does not see it; when it reaches Approvazione
    cliente it shows up "in arrivo" in her list and in her calendar (my_work.coming_to stops at a client's phase
    after the one the cover is in, never at the one it is in)."""
    with frozen(MONDAY) as clock:
        walker = Walker(team, clock, "video")
        w, p = walker.w, walker.p
        video = w.new_task(p["smm"], walker.project, TITLES["video"], priority="medium")
        w.choices(p["smm"], walker.project, video, riprese=SHOOTING.isoformat(), pubblicazione=PUBLICATION.isoformat())
        cover = Issue.objects.get(parent=video)
        w.passa(p["gr"], walker.project, cover)
        w.reviews(p["rev"], walker.project, cover, azione="visto")
        cover, _ = w.passa(p["gr"], walker.project, cover)
        assert phase_key(walker.project, cover) == "approvazione_cliente"
        assert row(w.your_work(p["acc"])["rows"], cover)["part"] == "adesso"
        due = cover.target_date
        entries = w.your_calendar(p["smm"], (due - timedelta(days=20)).isoformat(), due.isoformat())["entries"]
        assert str(cover.id) not in {e["id"] for e in entries}
        assert row(w.your_work(p["smm"])["rows"], cover) is None


@pytest.mark.django_db
def test_the_copy_of_a_site_works_in_design_e_copy(team):
    """Specifica 08, section 7, phase 2: "Design e copy, in parallelo | Grafico (moodboard, competitor, design); Copy
    (testi e wireframe)". The template of the site has the role Copy (Impostazioni del progetto, Ruoli), but no phase
    gives the task to it: the copy of the project never sees the site in Il tuo lavoro, neither now nor "in arrivo",
    and is never told. No decision in docs/decisioni.md takes the copy away from the phase."""
    with frozen(MONDAY) as clock:
        walker = Walker(team, clock, "sito")
        w, p = walker.w, walker.p
        task = w.new_task(p["acc"], walker.project, TITLES["sito"], priority="medium")
        assert row(w.your_work(p["cp"])["rows"], task) is not None  # in arrivo, as the graphic designer's
        task, _ = w.passa(p["acc"], walker.project, task)
        assert phase_key(walker.project, task) == "design_copy"
        assert p["cp"].id in executors(task)
        assert ("tocca_a_te", f"Tocca a te: {task.name}, fase Design e copy.") in w.notices(p["cp"], task)


@pytest.mark.django_db
def test_the_graphics_of_a_post_are_due_before_the_publication(team):
    """Specifica 08, section 5, phase 3 In grafica: "Consegna calcolata dall'urgenza, sempre prima della
    pubblicazione". A post to publish on Wednesday 11 November, Standard (7 working days): the structure is late
    already (10 working days before), it is approved on Tuesday 3, and In grafica the delivery cannot be Thursday 12,
    after the publication."""
    with frozen(MONDAY) as clock:
        walker = Walker(team, clock, "post")
        w, p, project = walker.w, walker.p, walker.project
        post = w.new_task(p["smm"], project, "Post festa del pane", priority="medium")
        w.choices(p["smm"], project, post, pubblicazione="2026-11-11")
        w.passa(p["smm"], project, post)
        w.go(working(MONDAY, 1))
        w.approval(p["acc"], project, post, esito="inviata")
        post, _ = w.approval(p["acc"], project, post, esito="approvata")
        post = Issue.objects.get(pk=post.pk)
        assert phase_key(project, post) == "grafica" and executors(post) == {p["gr"].id}
        assert post.target_date < date(2026, 11, 11), post.target_date
        # Rick, 23 November: at the latest the working day before, with the sentence in the Storico.
        assert post.target_date == date(2026, 11, 10)
        assert any(
            "al più tardi il giorno lavorativo prima della pubblicazione dell'11 novembre 2026" in text
            for _, text in w.history(p["gr"], project, post)
        ), w.history(p["gr"], project, post)
        # A later publication gives back the days of the urgency: Standard, 7 working days from Tuesday 3.
        w.choices(p["smm"], project, post, pubblicazione="2026-11-30")
        assert Issue.objects.get(pk=post.pk).target_date == working(date(2026, 11, 3), 7)


@pytest.mark.django_db
@pytest.mark.parametrize("template", ["video", "youtube"])
def test_the_editing_of_a_video_is_due_before_the_publication(team, template):
    """Rick, 23 November: the video's "In montaggio" too, at the latest the working day before the publication; on
    24 November also the YouTube video's."""
    with frozen(MONDAY) as clock:
        walker = Walker(team, clock, template)
        w, p, project = walker.w, walker.p, walker.project
        first = PATHS[template][0][1][0]
        video = w.new_task(p[first], project, TITLES[template], priority="medium")
        w.choices(p["smm"], project, video, riprese=MONDAY.isoformat(), pubblicazione="2026-11-05")
        keys = [key for key, _, _ in PATHS[template]]
        for index in range(keys.index("montaggio")):
            video, _ = walker.forward(PATHS[template], index, video)
        video = Issue.objects.get(pk=video.pk)
        assert phase_key(project, video) == "montaggio"
        assert video.target_date == date(2026, 11, 4), video.target_date
        assert any(
            "al più tardi il giorno lavorativo prima della pubblicazione del 5 novembre 2026" in text
            for _, text in w.history(p["ed"], project, video)
        )


@pytest.mark.django_db
def test_who_follows_is_told_when_the_client_s_yes_closes_the_task(team):
    """docs/proposta-notifiche.md, line 36: who follows a task without a part gets only the comments and the
    closing in Fatto. In the Brand and in the Onboarding the last phase is the client's OK: the yes, recorded by the
    Account, closes the task, and who follows is told as when somebody drags it on Fatto."""
    with frozen(MONDAY) as clock:
        walker = Walker(team, clock, "onboarding")
        w, p, project = walker.w, walker.p, walker.project
        task = w.new_task(p["acc"], project, TITLES["onboarding"], priority="medium")
        from plane.db.models import IssueSubscriber

        IssueSubscriber.objects.create(issue=task, subscriber=p["rev"], project_id=project.id)
        for index in range(len(PATHS["onboarding"]) - 1):
            task, _ = walker.forward(PATHS["onboarding"], index, task)
        assert phase_key(project, task) == "approvazione_cliente"
        assert [kind for kind, _ in w.notices(p["rev"], task)] == []  # the moves tell who follows nothing
        w.approval(p["acc"], project, task, esito="inviata")
        task, _ = w.approval(p["acc"], project, task, esito="approvata")
        assert phase_key(project, task) == "fatto"
        assert w.notices(p["rev"], task) == [("chiusa", f"Arianna ha chiuso {task.name}.")]
