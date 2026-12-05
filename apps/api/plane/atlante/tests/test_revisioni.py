# Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Release 0.4, the Revisioni section of a task (screen 10, approved by Rick on 26 October; requests 7 and 9):
the "Visto" of the reviewers, who corrects told only when all of them have looked, the corrections as rows
with a tick and an optional reference, the client's changes as a revision round or a micro fix, and "Cambia"
for who makes the change. Release 0.5 (Rick, 28 October): in "Revisione interna" the executor is who corrects,
the reviewers are the "Revisori" of the task and get a notice."""

import pytest

from plane.atlante import approvals, reviews
from plane.atlante.models import Correction, InternalReview, ProjectRole
from plane.atlante.tests.conftest import create, executors, logged_in, move
from plane.atlante.tests.test_approvazioni import answer, to_client
from plane.db.models import FileAsset, IssueActivity, Notification


def reviews_url(video, issue):
    return f"{video.atlante}/issues/{issue.id}/revisioni/"


def act(client, video, issue, **data):
    response = client.post(reviews_url(video, issue), data, format="json")
    assert response.status_code == 200, response.content
    return response.data["reviews"]


def refused(client, video, issue, **data):
    response = client.post(reviews_url(video, issue), data, format="json")
    assert response.status_code == 400, response.content
    return response.data["error"]


def notices(person, field):
    return list(
        Notification.objects.filter(receiver=person, data__issue_activity__field=field).values_list(
            "data__issue_activity__new_value", flat=True
        )
    )


def in_review(member, video, **data):
    """A reel edited by Virginia, now in the internal review of Giulia and Rick."""
    issue, _ = create(member, video, **data)
    issue = move(member, video, issue, "montaggio")
    return move(member, video, issue, "revisione_interna")


@pytest.mark.contract
@pytest.mark.django_db
def test_who_corrects_starts_when_everybody_has_looked(team, video):
    member = logged_in(team.membro)
    issue = in_review(member, video)
    assert executors(issue) == {video.virginia.id}  # who corrects, the editor of the reel
    assert notices(video.giulia, "atlante_to_review") == ["Revisione interna"]
    assert notices(video.rick, "atlante_to_review") == ["Revisione interna"]
    assert notices(video.virginia, "atlante_to_review") == []
    assert IssueActivity.objects.filter(issue=issue, comment="Revisori: Giulia, Rick.").exists()
    data = member.get(reviews_url(video, issue)).data["reviews"]
    (block,) = data["blocks"]
    # Round 0: the first version, the client has not asked for anything yet.
    assert (block["kind"], block["round"], block["open"], block["current"]) == ("interna", 0, True, True)
    assert [(r["name"], r["seen_at"]) for r in block["reviewers"]] == [("Giulia", None), ("Rick", None)]
    assert [person["name"] for person in block["fixers"]] == ["Virginia"]
    assert data["reference"] == "minuto" and (data["round"], data["included"]) == (0, 2)

    giulia, rick = logged_in(video.giulia), logged_in(video.rick)
    act(giulia, video, issue, azione="correzione", testo="Il titolo entra troppo presto.", riferimento="0:12")
    act(giulia, video, issue, azione="correzione", testo="Logo finale: 2 secondi in più.", riferimento="0:41")
    data = act(giulia, video, issue, azione="visto")
    block = data["blocks"][0]
    assert block["seen"] == 1 and block["all_seen_at"] is None
    assert [r["corrections"] for r in block["reviewers"]] == [2, 0]
    assert not data["me"]["can_mark_seen"]
    assert notices(video.virginia, "atlante_can_fix") == []  # Rick has not looked yet
    assert "Hai già segnato visto" in refused(giulia, video, issue, azione="visto")
    assert "solo chi rivede la task" in refused(member, video, issue, azione="visto")

    assert rick.get(reviews_url(video, issue)).data["reviews"]["me"]["can_mark_seen"]
    data = act(rick, video, issue, azione="visto")
    assert data["blocks"][0]["all_seen_at"] is not None
    assert notices(video.virginia, "atlante_can_fix") == ["2 correzioni"]
    line = IssueActivity.objects.filter(issue=issue, comment__startswith="Hanno guardato tutti").get()
    assert line.comment == "Hanno guardato tutti (Giulia, Rick): Virginia può correggere. Le correzioni sono 2."
    assert IssueActivity.objects.filter(issue=issue, actor=video.rick, comment__startswith="ha segnato visto").exists()
    issue.refresh_from_db()
    assert issue.state_id == video.states["revisione_interna"].id  # corrections are made in the same phase

    # Virginia ticks a row; the tick can be taken back.
    virginia = logged_in(video.virginia)
    first = data["blocks"][0]["corrections"][0]
    row = act(virginia, video, issue, azione="fatta", correzione=first["id"], fatta=True)["blocks"][0]["corrections"][0]
    assert row["done_by"]["name"] == "Virginia" and row["done_at"]
    row = act(virginia, video, issue, azione="fatta", correzione=first["id"], fatta=False)["blocks"][0]["corrections"][
        0
    ]
    assert row["done_at"] is None and row["done_by"] is None


@pytest.mark.contract
@pytest.mark.django_db
def test_without_corrections_who_corrects_hears_the_task_can_go_on(team, video):
    issue = in_review(logged_in(team.membro), video)
    act(logged_in(video.giulia), video, issue, azione="visto")
    act(logged_in(video.rick), video, issue, azione="visto")
    assert notices(video.virginia, "atlante_all_seen") == ["Revisione interna"]
    assert notices(video.davide, "atlante_all_seen") == []
    assert notices(video.virginia, "atlante_can_fix") == []


@pytest.mark.contract
@pytest.mark.django_db
def test_fewer_reviewers_who_have_all_looked_count_as_everybody(team, video):
    member = logged_in(team.membro)
    issue = in_review(member, video)
    act(logged_in(video.giulia), video, issue, azione="correzione", testo="Musica più bassa.")
    act(logged_in(video.giulia), video, issue, azione="visto")
    # Rick is no longer a reviewer of this task: Giulia was the only one left, and she has looked.
    response = member.patch(
        f"{video.atlante}/issues/{issue.id}/scelte/", {"revisore_interno": [str(video.giulia.id)]}, format="json"
    )
    assert response.status_code == 200, response.content
    assert executors(issue) == {video.virginia.id}  # the reviewers changed, who corrects did not
    assert notices(video.virginia, "atlante_can_fix") == ["1 correzione"]


@pytest.mark.contract
@pytest.mark.django_db
def test_a_new_pass_of_the_review_is_a_new_block(team, video):
    member = logged_in(team.membro)
    issue = in_review(member, video)
    act(logged_in(video.giulia), video, issue, azione="correzione", testo="Colori più caldi.")
    issue = move(member, video, issue, "montaggio")
    first = InternalReview.objects.get(issue=issue)
    assert first.closed_at is not None and set(first.reviewer_ids) == {str(video.giulia.id), str(video.rick.id)}
    # Back in production, without changes of the client: no round in progress.
    assert "Non c'è un giro in corso" in refused(member, video, issue, azione="correzione", testo="Altro.")

    issue = move(member, video, issue, "revisione_interna")
    data = member.get(reviews_url(video, issue)).data["reviews"]
    assert [(b["kind"], b["round"], b["open"]) for b in data["blocks"]] == [("interna", 0, True), ("interna", 0, False)]
    assert [r["name"] for r in data["blocks"][1]["reviewers"]] == ["Giulia", "Rick"]
    assert len(data["blocks"][1]["corrections"]) == 1


@pytest.mark.contract
@pytest.mark.django_db
def test_the_client_asks_changes_with_corrections_and_who_corrects_decides(team, video):
    member = logged_in(team.membro)
    issue, _ = create(member, video)
    issue = to_client(member, video, issue, "approvazione_cliente")
    issue, _ = answer(
        member,
        video,
        issue,
        esito="modifiche",
        nota="La musica è troppo alta.",
        conta=True,
        correzioni=[{"testo": "Abbassare la musica sotto la voce", "riferimento": "0:20"}],
    )
    assert issue.state_id == video.states["montaggio"].id
    line = IssueActivity.objects.filter(issue=issue, comment__startswith="Il cliente ha chiesto").get()
    assert "Le correzioni sono 1." in line.comment

    data = member.get(reviews_url(video, issue)).data["reviews"]
    (block,) = data["blocks"]
    assert (block["kind"], block["round"], block["change"], block["current"]) == (
        "cliente",
        1,
        "giro di revisione, file _2",
        True,
    )
    assert block["note"] == "La musica è troppo alta." and block["recorded_by"] == "Membro"
    assert [(c["reference"], c["text"]) for c in block["corrections"]] == [
        ("0:20", "Abbassare la musica sotto la voce")
    ]
    assert (data["round"], data["included"], data["extra"]) == (1, 2, False)  # the first of the two rounds
    assert not data["me"]["can_change_type"]

    # Who makes the change decides: Virginia, the editor, the executor of the phase the task went back to.
    assert refused(member, video, issue, azione="cambia", conta=False) == "Lo decide chi fa la modifica: Virginia."
    virginia = logged_in(video.virginia)
    assert virginia.get(reviews_url(video, issue)).data["reviews"]["me"]["can_change_type"]
    data = act(virginia, video, issue, azione="cambia", conta=False)
    assert data["blocks"][0]["change"] == "micro correzione, non conta" and data["round"] == 0
    assert approvals.used_rounds(issue) == 0
    assert IssueActivity.objects.filter(
        issue=issue, actor=video.virginia, comment__contains="micro correzione, non conta"
    ).exists()
    assert refused(virginia, video, issue, azione="cambia", conta=False) == "È già così."

    # A correction written now goes with the client's changes being made.
    data = act(member, video, issue, azione="correzione", testo="Anche il logo più grande.")
    assert len(data["blocks"][0]["corrections"]) == 2

    # Sent again: still round 1, the micro fix did not count. Virginia changes her mind: the round follows.
    issue = to_client(member, video, issue, "approvazione_cliente")
    assert approvals.open_approval(issue).round == 1
    act(virginia, video, issue, azione="cambia", conta=True)
    assert approvals.open_approval(issue).round == 2


@pytest.mark.contract
@pytest.mark.django_db
def test_the_third_round_with_two_included_is_extra(team, video):
    """Rick, 10 November: with "2 revisioni incluse" the client has two requests for changes for free; the third
    is the first paid (before, Atlante made the second one paid)."""
    member = logged_in(team.membro)
    issue, _ = create(member, video)
    for _ in range(2):
        issue = to_client(member, video, issue, "approvazione_cliente")
        issue, _ = answer(member, video, issue, esito="modifiche", nota="Ancora.")
    data = member.get(reviews_url(video, issue)).data["reviews"]
    assert [b["change"] for b in data["blocks"]] == ["giro di revisione, file _3", "giro di revisione, file _2"]
    assert not data["extra"] and data["round"] == 2
    issue = to_client(member, video, issue, "approvazione_cliente")
    issue, _ = answer(member, video, issue, esito="modifiche", nota="Ancora una volta.")
    data = member.get(reviews_url(video, issue)).data["reviews"]
    assert [b["change"] for b in data["blocks"]][0] == "giro extra 1, a pagamento"
    assert [b["extra"] for b in data["blocks"]] == [True, False, False]
    assert [b["extra_number"] for b in data["blocks"]] == [1, 0, 0]
    assert data["extra"] and data["round"] == 3 and data["extra_number"] == 1

    # The same name of the round everywhere (Rick, 10 November, second round): the internal review of the paid
    # round is "giro extra 1" too, in the section and in the Storico, never "giro 3".
    issue = move(member, video, issue, "revisione_interna")
    block = member.get(reviews_url(video, issue)).data["reviews"]["blocks"][0]
    assert (block["kind"], block["round"], block["extra"], block["extra_number"]) == ("interna", 3, True, 1)
    act(logged_in(video.giulia), video, issue, azione="visto")
    assert IssueActivity.objects.filter(
        issue=issue, comment__endswith="(revisione interna, giro extra 1)."
    ).exists()
    assert reviews.round_name(0, 2) == "prima versione" and reviews.round_name(2, 2) == "giro 2"


@pytest.mark.contract
@pytest.mark.django_db
def test_the_paid_rounds_are_numbered(team, video):
    """Rick, 11 November: "Giro extra 1", "Giro extra 2", everywhere, so that two paid rounds are told apart (before,
    from the second paid round on, it always said "Giro extra")."""
    assert [reviews.round_name(number, 2) for number in range(5)] == [
        "prima versione",
        "giro 1",
        "giro 2",
        "giro extra 1",
        "giro extra 2",
    ]
    assert reviews.round_name(1, 0) == "giro extra 1"  # a contract without rounds: the first request is paid
    assert reviews.round_name(3) == "giro 3"  # without the rounds of the contract, only the number

    member = logged_in(team.membro)
    issue, _ = create(member, video)
    for _ in range(4):
        issue = to_client(member, video, issue, "approvazione_cliente")
        issue, _ = answer(member, video, issue, esito="modifiche", nota="Ancora.")
    data = member.get(reviews_url(video, issue)).data["reviews"]
    assert [b["change"] for b in data["blocks"]] == [
        "giro extra 2, a pagamento",
        "giro extra 1, a pagamento",
        "giro di revisione, file _3",
        "giro di revisione, file _2",
    ]
    assert [b["extra_number"] for b in data["blocks"]] == [2, 1, 0, 0]
    assert (data["round"], data["extra"], data["extra_number"]) == (4, True, 2)
    # The history and the notice say the same number.
    last = IssueActivity.objects.filter(issue=issue, comment__startswith="Il cliente ha chiesto").latest("created_at")
    assert "Comincia il giro extra 2, a pagamento: il contratto comprende 2 giri." in last.comment
    # A micro fix after the paid rounds has no number of its own.
    issue = to_client(member, video, issue, "approvazione_cliente")
    issue, _ = answer(member, video, issue, esito="modifiche", nota="Una virgola.", conta=False)
    block = member.get(reviews_url(video, issue)).data["reviews"]["blocks"][0]
    assert (block["counts"], block["extra"], block["extra_number"]) == (False, False, 0)


@pytest.mark.contract
@pytest.mark.django_db
def test_the_reference_follows_the_kind_of_work_and_images_are_attached(team, video):
    member = logged_in(team.membro)
    issue = in_review(member, video)
    response = member.patch(f"{video.atlante}/issues/{issue.id}/scelte/", {"tipo": "carosello"}, format="json")
    assert response.status_code == 200
    assert member.get(reviews_url(video, issue)).data["reviews"]["reference"] == "slide"
    member.patch(f"{video.atlante}/issues/{issue.id}/scelte/", {"tipo": "post"}, format="json")
    assert member.get(reviews_url(video, issue)).data["reviews"]["reference"] == "immagine"

    image = FileAsset.objects.create(
        workspace=team.ws,
        project_id=video.project.id,
        issue=issue,
        entity_type=FileAsset.EntityTypeContext.ISSUE_ATTACHMENT,
        asset="spazio-prova/segni.png",
        attributes={"name": "segni.png", "type": "image/png", "size": 10},
        size=10,
        is_uploaded=True,
    )
    data = act(member, video, issue, azione="correzione", testo="Il prezzo, vedi il segno.", allegato=str(image.id))
    attachment = data["blocks"][0]["corrections"][0]["attachment"]
    assert attachment["name"] == "segni.png" and attachment["url"].endswith(f"/attachments/{image.id}/")
    other, _ = create(member, video)
    image.issue = other
    image.save()
    assert "allegata a questa task" in refused(
        member, video, issue, azione="correzione", testo="X", allegato=str(image.id)
    )
    assert "allegata a questa task" in refused(member, video, issue, azione="correzione", testo="X", allegato="no")
    assert "Scrivi la correzione" in refused(member, video, issue, azione="correzione", testo="  ")
    assert Correction.objects.filter(issue=issue).count() == 1


@pytest.mark.contract
@pytest.mark.django_db
def test_guests_never_see_the_section(team, video):
    issue = in_review(logged_in(team.membro), video)
    assert logged_in(team.ospite).get(reviews_url(video, issue)).status_code == 403
    assert logged_in(team.membro).get(reviews_url(video, issue)).status_code == 200


@pytest.mark.contract
@pytest.mark.django_db
def test_a_task_never_reviewed_has_no_section(team, video):
    member = logged_in(team.membro)
    issue, _ = create(member, video)
    assert member.get(reviews_url(video, issue)).data == {"reviews": None}


@pytest.mark.contract
@pytest.mark.django_db
def test_with_nobody_in_the_role_who_did_the_work_corrects(team, video):
    member = logged_in(team.membro)
    issue = in_review(member, video)
    ProjectRole.objects.filter(project=video.project, role="editor").delete()  # only the link rows
    block = member.get(reviews_url(video, issue)).data["reviews"]["blocks"][0]
    assert [person["name"] for person in block["fixers"]] == ["Virginia"]  # she edited it
