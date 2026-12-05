# Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""End-to-end path of the view "Produzione video" of the Sfera (compito 03, pezzo 9), on the world of the Video path
of the rules reviewer: a reel enters Girato, who gives out the videos finds it in the view with "Scegli editor e
urgenza", the lead videomaker chooses, the card is dragged from Girato to In montaggio from the view and then closed
in Fatto, with the same rules and the same Storico as in the board of its project.
Rules: docs/proposta-bacheca-di-reparto.md ("Come diventa", checks 6, 9, 10, 12 and 13) and, for the closing,
docs/proposta-chiudere-e-duplicare.md (first part). The interface moves a card of the view through Plane's own address
of the task, with the state the Sfera gives for that phase in the project of the card: this path does the same."""

import pytest

from plane.atlante.sfera_views import make_produzione_video
from plane.atlante.tests.percorsi import executors, frozen, row, working
from plane.atlante.tests.test_percorso_video import MONDAY, SHOOTING, TITLE, VideoPath, run_until
from plane.db.models import Issue

VIEWS = "/api/atlante/workspaces/spazio-prova/sfera/viste/"


@pytest.fixture
def path(team):
    with frozen(MONDAY) as clock:
        yield VideoPath(team, clock)


def board(path, viewer):
    """The Sfera as the view asks it: the card of the reel, the path of the Video and the phases of its project."""
    response = path.w.sfera(viewer)
    assert response.status_code == 200, response.content
    payload = response.json()
    card = row(payload["issues"], path.video)
    return card, payload["phases"]["video"], payload["phase_states"][str(path.project.id)]


@pytest.mark.django_db
def test_from_girato_to_in_montaggio_from_the_view_then_closed(path):
    w, p, project = path.w, path.p, path.project
    run_until(path, "script")
    w.go(SHOOTING)
    path.everybody_reads()

    # Pietro has shot: the reel enters Girato, the phase of Ilaria, lead videomaker.
    w.passa(p["pietro"], project, path.video)
    assert path.state()[0] == "girato"
    # Check 6 (0.5): "Scegli editor e urgenza" reaches her and nobody else.
    assert path.notices("ilaria") == [("tocca_a_te", f"Scegli editor e urgenza: {TITLE}, fase Girato.")]
    for other in ("serena", "bruno", "lorenzo", "ottavia"):
        assert path.notices(other) == []

    # The view of the test data, made once; Lorenzo, project manager, sees the Sfera and opens it.
    view, _ = make_produzione_video(w.ws, w.admin)
    listed = w.as_(p["lorenzo"]).get(VIEWS).json()["views"]
    assert [(one["id"], one["name"], one["can_edit"]) for one in listed] == [(str(view.id), "Produzione video", False)]
    settings = listed[0]["settings"]
    assert (settings["workType"], settings["columns"], settings["rows"]) == ("video", "fasi", "persona")
    # Serena, who edits, and Nadia, outside the project, have neither the Sfera nor its views.
    for outsider in ("serena", "nadia"):
        assert w.as_(p[outsider]).get(VIEWS).status_code == 403
        assert w.sfera(p[outsider]).status_code == 403

    # Check 9: in Girato, in the row of who has the task now, with the yellow label.
    card, columns, states = board(path, p["lorenzo"])
    assert card["atlante_work_type"] == "video" and card["atlante_phase"] == "girato"
    assert card["assignee_ids"] == [str(p["ilaria"].id)] and card["atlante_choose_role"] == "editor"
    # Check 8: Girato and In montaggio are columns of the view, Fatto is closed in the bar.
    keys = [column["key"] for column in columns]
    assert keys.index("girato") + 1 == keys.index("montaggio")
    assert "girato" not in settings["closedPhases"] and "montaggio" not in settings["closedPhases"]
    assert "fatto" in settings["closedPhases"]

    # Ilaria chooses the editor and the urgency in the sheet: the label goes, the delivery follows the urgency.
    w.choices(p["ilaria"], project, path.video, editor=[str(p["serena"].id)])
    video = w.patch(p["ilaria"], project, path.video, priority="high")
    assert video.target_date == working(SHOOTING, 3)
    card, _, states = board(path, p["lorenzo"])
    assert card["atlante_choose_role"] is None and card["priority"] == "high"

    # Check 10: Lorenzo drags the card from Girato to In montaggio in the view. The same rules as in the board of the
    # project: the editor chosen has it, the delivery counts from the urgency, the cover follows the video.
    assert states["montaggio"] == str(project.states["montaggio"].id)
    video = w.patch(p["lorenzo"], project, path.video, state_id=states["montaggio"])
    assert path.state()[0] == "montaggio" and executors(video) == {p["serena"].id}
    assert video.target_date == working(SHOOTING, 3)
    assert path.notices("serena") == [("tocca_a_te", f"Tocca a te: {TITLE}, fase In montaggio.")]
    cover = Issue.objects.get(pk=path.cover.pk)
    assert cover.target_date == video.target_date
    # The same Storico: who moved the card, and what the phase did.
    moved = [line for author, line in w.history(p["ottavia"], project, path.video) if "In montaggio" in line]
    assert len(moved) == 1 and moved[0].startswith("L'esecutore è passato da Ilaria a Serena con la fase In montaggio")
    # In the view the card is now in In montaggio, in the row of Serena.
    card, _, _ = board(path, p["lorenzo"])
    assert (card["atlante_phase"], card["assignee_ids"], card["atlante_moment"]) == (
        "montaggio",
        [str(p["serena"].id)],
        "in_lavorazione",
    )
    path.everybody_reads()

    # Check 12: closed in Fatto from the view, on the square of the bar. The notice is yellow, because the reel skips
    # the review, the client and the publication: the same sentence as in the board of the project.
    closing = w.closing(p["lorenzo"], project, path.video, "montaggio")
    assert closing["in_order"] is False and closing["code"] == f"ORSV-{video.sequence_id}"
    assert closing["skipped"][-3:] == ["Revisione interna", "Approvazione cliente", "Schedulato o pubblicato"]
    assert "Girato" not in closing["skipped"] and "In montaggio" not in closing["skipped"]
    delivery = video.target_date
    assert states["fatto"] == str(project.states["fatto"].id)
    video = w.patch(p["lorenzo"], project, path.video, state_id=states["fatto"])
    assert path.state()[0] == "fatto" and video.completed_at is not None
    assert path.lines()[-1].startswith("ha chiuso la task, da In montaggio")
    card, _, _ = board(path, p["lorenzo"])
    assert (card["atlante_phase"], card["atlante_moment"]) == ("fatto", "fatto")

    # Annulla of the notice: the task goes back to In montaggio exactly as it was.
    video = w.patch(p["lorenzo"], project, path.video, state_id=states["montaggio"])
    assert path.state()[0] == "montaggio" and video.completed_at is None
    assert executors(video) == {p["serena"].id} and video.target_date == delivery
    assert path.lines()[-1] == "ha riaperto la task: torna nella fase In montaggio."
    assert path.notices("serena") == []  # going back tells nobody
    card, _, _ = board(path, p["lorenzo"])
    assert (card["atlante_phase"], card["assignee_ids"]) == ("montaggio", [str(p["serena"].id)])
