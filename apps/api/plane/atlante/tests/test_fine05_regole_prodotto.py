# Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Rules reviewer, end of release 0.5 (23 November 2026), part A: delicate rules of the product that had no test of
their own. Every check reads the rule from the documents (docs/decisioni.md, the newest wins) and acts through the
addresses the interface calls. Only invented people and clients."""

from datetime import date

import pytest

from plane.atlante.models import Correction, ProjectRole, ReviewSeen
from plane.atlante.tests.percorsi import World, frozen, phase_key, working
from plane.atlante.tests.conftest import logged_in
from plane.atlante.tests.test_percorso_video import VideoPath, run_until
from plane.atlante.tests.test_reparto_05 import PRODUZIONE_VIDEO, VIEWS
from plane.db.models import Issue

MONDAY = date(2026, 11, 2)


@pytest.fixture
def path(team):
    with frozen(MONDAY) as clock:
        yield VideoPath(team, clock)


# Video annullato and its cover (docs/decisioni.md, 10 November, lines 171 and 180) ---------------------------------


@pytest.mark.django_db
def test_a_cover_already_done_stays_done_when_the_video_is_cancelled(path):
    """docs/decisioni.md line 171: "quando un video va in Annullato anche la sua copertina va in Annullato [...]. Se
    la copertina era già fatta, resta fatta"."""
    run_until(path, "cover")  # the cover is approved by the client: Fatto
    w, p = path.w, path.p
    assert Issue.objects.get(pk=path.cover.pk).state.group == "completed"
    w.move(p["ottavia"], path.project, path.video, "annullato")
    assert path.state()[0] == "annullato"
    cover = Issue.objects.get(pk=path.cover.pk)
    assert cover.state.group == "completed" and cover.completed_at is not None
    assert not any("ha annullato anche la copertina" in line for line in path.lines())


@pytest.mark.django_db
def test_a_sub_task_that_is_not_a_cover_is_left_alone_when_the_video_is_cancelled(path):
    """docs/decisioni.md line 180: "le sotto-task che non sono copertine non si toccano". The cover goes to Annullato
    with the video, a sub-task of another kind stays where it is."""
    path.create()
    w, p = path.w, path.p
    sub = w.new_task(p["bruno"], path.project, "Sottotitoli in inglese", parent=str(path.video.id), priority="medium")
    before = Issue.objects.get(pk=sub.pk).state_id
    w.move(p["ottavia"], path.project, path.video, "annullato")
    assert Issue.objects.get(pk=path.cover.pk).state.group == "cancelled"
    after = Issue.objects.get(pk=sub.pk)
    assert after.state_id == before and after.state.group != "cancelled"


# "Tocca a te" also to who already had the task (docs/decisioni.md, 10 November, line 179) ---------------------------


@pytest.mark.django_db
def test_tocca_a_te_reaches_who_already_had_the_task_when_someone_else_moves_it(team):
    """docs/decisioni.md line 179: ""Tocca a te" arriva a tutti gli esecutori della fase nuova, anche a chi aveva già
    la task, tranne a chi ha fatto il passaggio". Onboarding: Questionario del brand (the responsible) and Materiali e
    accessi (the Account) are both of Ernesto; Gilda, project manager, moves the task from the board. The case of
    Girato has its own notice ("Scegli editor e urgenza"), so this is the only check of the general rule."""
    with frozen(MONDAY) as clock:
        w = World(team, clock)
        ernesto = w.person("ernesto", "Ernesto")
        fosca = w.person("fosca", "Fosca")
        gilda = w.person("gilda", "Gilda")
        project = w.project(
            "onboarding",
            "Studio Ginepro - Onboarding",
            "STGN",
            ernesto,
            [ernesto, fosca, gilda],
            {"social_media_manager": [fosca], "project_manager": [gilda]},
            w.client("Studio Ginepro", "STGN", 2),
        )
        title = "Onboarding Studio Ginepro"
        task = w.new_task(ernesto, project, title, priority="medium")
        w.passa(ernesto, project, task)
        assert phase_key(project, task) == "questionario"
        w.read_all(ernesto)
        w.move(gilda, project, Issue.objects.get(pk=task.pk), "materiali")
        assert phase_key(project, task) == "materiali"
        assert ("tocca_a_te", f"Tocca a te: {title}, fase Materiali e accessi.") in w.notices(ernesto, task)
        assert Issue.objects.get(pk=task.pk).target_date == working(MONDAY, 5)


# "Il Visto non si toglie e nessuna correzione si cancella" (docs/decisioni.md, 27 October, line 85) -----------------


@pytest.mark.django_db
def test_the_visto_is_never_taken_back_and_no_correction_is_deleted(path):
    """docs/decisioni.md line 85: "Il "Visto" non si toglie e nessuna correzione si cancella: la spunta sì". Through
    the address of the Revisioni section: no way to take a "Visto" back or to delete a correction, the tick comes and
    goes and the row stays."""
    run_until(path, "cover")
    w, p = path.w, path.p
    video, _ = w.passa(p["serena"], path.project, path.video)
    assert phase_key(path.project, video) == "revisione_interna"
    w.reviews(p["marta"], path.project, video, azione="correzione", testo="Logo più grande", riferimento="0:41")
    w.reviews(p["marta"], path.project, video, azione="visto")
    seen = ReviewSeen.objects.filter(review__issue=video).count()
    corrections = Correction.objects.filter(issue=video).count()
    assert (seen, corrections) == (1, 1)

    url = f"{path.project.atlante}/issues/{video.id}/revisioni/"
    marta = w.as_(p["marta"])
    assert w.reviews_refused(p["marta"], path.project, video, azione="visto") == "Hai già segnato visto."
    assert "Indica l'azione" in w.reviews_refused(p["marta"], path.project, video, azione="togli_visto")
    assert "Indica l'azione" in w.reviews_refused(p["marta"], path.project, video, azione="elimina")
    assert marta.delete(url).status_code == 405
    assert marta.put(url, {"azione": "visto"}, format="json").status_code == 405
    assert marta.patch(url, {"azione": "visto"}, format="json").status_code == 405

    blocks = w.reviews(p["serena"], path.project, video)["blocks"]
    (row,) = [r for b in blocks if b["current"] for r in b["corrections"]]
    w.reviews(p["serena"], path.project, video, azione="fatta", correzione=row["id"], fatta=True)
    w.reviews(p["serena"], path.project, video, azione="fatta", correzione=row["id"], fatta=False)
    assert ReviewSeen.objects.filter(review__issue=video).count() == seen
    assert Correction.objects.filter(issue=video).count() == corrections
    assert Correction.objects.get(pk=row["id"]).done_at is None


# "Chi la vede" starts from "Solo io" (docs/decisioni.md, 16 November, line 228) -----------------------------------


@pytest.mark.django_db
def test_a_view_is_shared_only_when_someone_chooses_it(team, video):
    """docs/decisioni.md line 228: ""Chi la vede" nella finestra Nuova vista parte da "Solo io"; per condividerla si
    sceglie apposta "Chi vede la Sfera"" (from the test: starting from the shared one, who does not look makes it
    for everybody). The window sends "io"; a request without the choice should not share the view either."""
    # Davide, project manager of the Video project, sees the Sfera and makes its views.
    ProjectRole.objects.create(project=video.project, role="project_manager", member=video.davide)
    body = {key: value for key, value in PRODUZIONE_VIDEO.items() if key != "access"}
    response = logged_in(video.davide).post(VIEWS, body, format="json")
    assert response.status_code == 201, response.content
    assert response.json()["access"] == "io"
