# Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Release 0.4, the new board card (screen 5, approved by Rick on 26 October): the lists of tasks carry what
the card needs for its one label, without asking the server task by task: the client's approval in the phase,
the revision rounds and the "Visto" of the open internal review."""

import pytest

from plane.atlante.models import Client, ProjectClient
from plane.atlante.reviews import task_reviewers
from plane.atlante.tests.conftest import create, logged_in, move
from plane.atlante.tests.test_approvazioni import answer, to_client
from plane.atlante.tests.test_revisioni import act, in_review


def cards(client, video):
    rows = client.get(f"{video.base}/issues/").data["results"]
    return {row["name"]: row for row in rows}


@pytest.mark.contract
@pytest.mark.django_db
def test_the_list_carries_what_the_card_shows(team, video):
    member = logged_in(team.membro)
    ProjectClient.objects.create(
        project=video.project,
        workspace=team.ws,
        client=Client.objects.create(workspace=team.ws, name="Alfa Biscotti", code="ALFB", included_revisions=1),
    )
    reviewed = in_review(member, video, name="Reel in revisione")
    act(logged_in(video.giulia), video, reviewed, azione="visto")
    ready, _ = create(member, video, name="Reel pronto")
    ready = move(member, video, ready, "approvazione_cliente")
    waiting, _ = create(member, video, name="Reel dal cliente")
    to_client(member, video, waiting, "approvazione_cliente")
    extra, _ = create(member, video, name="Reel con un giro in più")
    extra = to_client(member, video, extra, "approvazione_cliente")
    answer(member, video, extra, esito="modifiche", nota="Ancora.")
    plain, _ = create(member, video, name="Reel nuovo")

    rows = cards(member, video)
    row = rows["Reel in revisione"]
    assert row["atlante_review_open"] is True
    assert [str(seen) for seen in row["atlante_seen_ids"]] == [str(video.giulia.id)]
    # "Visto N di M" counts who has to look, the reviewers of the task, not who corrects (the executor).
    assert [str(person) for person in row["atlante_reviewer_ids"]] == task_reviewers(reviewed)
    assert (rows["Reel pronto"]["atlante_approval_status"], rows["Reel pronto"]["atlante_approval_consent"]) == (
        "da_inviare",
        False,
    )
    assert rows["Reel dal cliente"]["atlante_approval_status"] == "attesa"
    assert rows["Reel dal cliente"]["atlante_approval_due"] is not None
    row = rows["Reel con un giro in più"]
    assert (row["atlante_rounds_used"], row["atlante_rounds_included"]) == (1, 1)  # the next round is paid
    row = rows["Reel nuovo"]
    assert row["atlante_review_open"] is False and row["atlante_seen_ids"] == []
    assert row["atlante_reviewer_ids"] == []  # nobody has to look outside an internal review
    assert row["atlante_approval_status"] is None and row["atlante_rounds_used"] == 0
    assert row["atlante_rounds_included"] == 1  # the client's contract


@pytest.mark.contract
@pytest.mark.django_db
def test_a_task_without_client_counts_the_usual_two_rounds(team, video):
    member = logged_in(team.membro)
    create(member, video, name="Reel senza cliente")
    assert cards(member, video)["Reel senza cliente"]["atlante_rounds_included"] == 2
