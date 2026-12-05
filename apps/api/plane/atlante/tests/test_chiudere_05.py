# Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Closing a task in Fatto (compito 03, pezzo 7; docs/proposta-chiudere-e-duplicare.md, "Controlli prima di dire che
è finito"): the notice, the history, "Annulla" that takes everything back, "Festeggia con Faust"."""

from datetime import date, timedelta
from unittest import mock

import pytest
from crum import impersonate
from django.utils import timezone

from plane.atlante.closing import UNDO_WINDOW, open_text, skipped_text
from plane.atlante.home import home_payload
from plane.atlante.models import (
    ClientApproval,
    Correction,
    InternalReview,
    PartDone,
    PersonPreference,
    PhaseEntry,
    ProjectTemplate,
    ReviewSeen,
)
from plane.atlante.tests.conftest import create, executors, logged_in, move
from plane.db.models import Issue, IssueActivity, IssueSubscriber, Notification, ProjectMember

DAY = date(2026, 11, 5)


def history(issue):
    return [
        (activity.actor.first_name, activity.comment)
        for activity in IssueActivity.objects.filter(issue=issue, field="atlante_task").order_by("created_at")
    ]


def closing_of(client, video, issue, before, after="fatto"):
    states = video.states
    response = client.get(
        f"{video.atlante}/issues/{issue.id}/chiusura/?da={states[before].id}&a={states[after].id}"
    )
    assert response.status_code == 200, response.content
    return response.json()


def covers_done(video, issue):
    """Every new video has its cover as a sub-task (request 36): done, so the video is in order."""
    Issue.objects.filter(parent=issue).update(state=video.states["fatto"], completed_at=timezone.now())


@pytest.fixture
def scheduled(team, video):
    """A video in "Schedulato o pubblicato", Giulia's phase, with its cover done and Edoardo who follows it."""
    # "Nessuna urgenza", chosen on purpose: the delivery stays the one given here (a new task without the urgency
    # in the request starts as Standard since 10 November, and its phases would count the delivery again).
    issue, _ = create(logged_in(video.davide), video, target_date=DAY.isoformat(), priority="none")
    covers_done(video, issue)
    issue = move(logged_in(video.davide), video, issue, "pubblicazione")
    IssueSubscriber.objects.create(issue=issue, subscriber=video.edoardo, project=video.project)
    Notification.objects.all().delete()
    return issue


@pytest.mark.unit
@pytest.mark.django_db
def test_closing_in_order_says_the_task_and_writes_who_and_from_where(team, video, scheduled):
    """Controls 1-2: from Schedulato o pubblicato to Fatto, everything in order: "ALFV-9 è fatta", green; the
    history says "Giulia ha chiuso la task, da Schedulato o pubblicato"."""
    giulia = logged_in(video.giulia)
    seen = closing_of(giulia, video, scheduled, "pubblicazione")
    assert seen["code"] == f"DLTV-{scheduled.sequence_id}" and seen["name"] == scheduled.name
    assert seen["skipped"] == [] and seen["corrections"] == 0 and seen["subtasks"] == 0
    assert seen["channels"] is None and seen["in_order"] is True and seen["from"] == "Schedulato o pubblicato"

    issue = move(giulia, video, scheduled, "fatto")
    assert issue.completed_at is not None
    assert history(issue)[-1] == ("Giulia", "ha chiuso la task, da Schedulato o pubblicato.")


@pytest.mark.unit
@pytest.mark.django_db
def test_closing_with_phases_skipped_is_yellow_and_the_history_writes_them(team, video):
    """Control 4: from Revisione interna to Fatto it closes; the notice says "Ha saltato Approvazione cliente e
    Schedulato o pubblicato.", and so does the history. No Faust, even with "Sempre" (control 13)."""
    issue, _ = create(logged_in(video.davide), video)
    covers_done(video, issue)
    issue = move(logged_in(video.davide), video, issue, "revisione_interna")
    PersonPreference.objects.create(member=video.davide, faust=PersonPreference.ALWAYS)
    davide = logged_in(video.davide)
    seen = closing_of(davide, video, issue, "revisione_interna")
    assert seen["skipped"] == ["Approvazione cliente", "Schedulato o pubblicato"]
    assert seen["skipped_text"] == "Ha saltato Approvazione cliente e Schedulato o pubblicato."
    assert seen["in_order"] is False and seen["faust"] is False

    issue = move(davide, video, issue, "fatto")
    assert history(issue)[-1] == (
        "Davide",
        "ha chiuso la task, da Revisione interna. Ha saltato Approvazione cliente e Schedulato o pubblicato.",
    )


@pytest.mark.unit
@pytest.mark.django_db
def test_the_cover_phase_is_not_skipped_by_a_video_and_long_skips_are_counted(team, video):
    issue, _ = create(logged_in(video.davide), video)
    issue = move(logged_in(video.davide), video, issue, "montaggio")
    seen = closing_of(logged_in(video.davide), video, issue, "montaggio")
    # The video does not go through "Copertina in grafica": its cover is a task of its own.
    assert seen["skipped"] == ["Revisione interna", "Approvazione cliente", "Schedulato o pubblicato"]
    seen = closing_of(logged_in(video.davide), video, issue, "script")
    assert seen["skipped_text"] == "Ha saltato 7 fasi, da Approvazione script a Schedulato o pubblicato."
    assert skipped_text(["Approvazione cliente"]) == "Ha saltato Approvazione cliente."


@pytest.mark.unit
@pytest.mark.django_db
def test_corrections_without_a_tick_and_subtasks_to_do_are_said(team, video, scheduled):
    """The notice and the history say what is still open: corrections without a tick, sub-tasks to do."""
    review = InternalReview.objects.create(issue=scheduled, opened_on=DAY)
    for words in ("Logo più grande", "Musica più bassa"):
        Correction.objects.create(issue=scheduled, review=review, text=words)
    Correction.objects.create(issue=scheduled, review=review, text="Già fatta", done_at=timezone.now())
    child, _ = create(logged_in(video.davide), video, name="Sottotitoli", parent=str(scheduled.id))
    giulia = logged_in(video.giulia)
    seen = closing_of(giulia, video, scheduled, "pubblicazione")
    assert (seen["corrections"], seen["subtasks"], seen["in_order"]) == (2, 1, False)
    assert seen["open_text"] == "Restano 2 correzioni senza spunta e 1 sotto-task da fare."
    assert open_text({"corrections": 1, "subtasks": 0, "channels": None}) == "Resta 1 correzione senza spunta."

    issue = move(giulia, video, scheduled, "fatto")
    assert history(issue)[-1][1] == (
        "ha chiuso la task, da Schedulato o pubblicato. Restano 2 correzioni senza spunta e 1 sotto-task da fare."
    )
    assert Issue.objects.get(pk=child.pk).completed_at is None  # closes anyway, nothing else changes


@pytest.mark.unit
@pytest.mark.django_db
def test_annulla_puts_everything_back_notices_included(team, video, scheduled):
    """Control 3 and 9: Annulla takes the task back to Schedulato o pubblicato; the history writes the two moves;
    the notice "Chiusa in Fatto" to who follows and Giulia's part done in "Fatte oggi" go away."""
    giulia = logged_in(video.giulia)
    order = scheduled.sort_order

    def done_today():
        with mock.patch("plane.atlante.phases.today", return_value=timezone.localdate()):
            return home_payload(team.ws, video.giulia)["done_today"]

    before = done_today()
    issue = move(giulia, video, scheduled, "fatto")
    assert done_today() != before
    assert Notification.objects.filter(receiver=video.edoardo, entity_identifier=issue.id).count() == 1
    closed_parts = PartDone.objects.filter(issue=issue, to_state=video.states["fatto"])
    assert list(closed_parts.values_list("member_id", flat=True)) == [video.giulia.id]

    response = giulia.patch(
        f"{video.base}/issues/{issue.id}/",
        {"state_id": str(video.states["pubblicazione"].id), "sort_order": order},
        format="json",
    )
    assert response.status_code == 204, response.content
    issue = Issue.objects.get(pk=issue.pk)
    assert issue.state_id == video.states["pubblicazione"].id and issue.sort_order == order
    assert issue.completed_at is None
    assert [line for _, line in history(issue)][-2:] == [
        "ha chiuso la task, da Schedulato o pubblicato.",
        "ha riaperto la task: torna nella fase Schedulato o pubblicato.",
    ]
    assert not Notification.objects.filter(receiver=video.edoardo, entity_identifier=issue.id).exists()
    assert not closed_parts.exists()
    # Giulia's Home: "Fatte oggi" is as before the closing.
    assert done_today() == before


def giulias_home(team, video):
    with mock.patch("plane.atlante.phases.today", return_value=timezone.localdate()):
        payload = home_payload(team.ws, video.giulia)
    return {row["id"] for row in payload["mine"]}, {row["id"] for row in payload["done_today"]}


def back(client, video, issue, phase, order):
    """ "Annulla" of the notice: the phase and the place it came from."""
    response = client.patch(
        f"{video.base}/issues/{issue.id}/", {"state_id": str(video.states[phase].id), "sort_order": order}, format="json"
    )
    assert response.status_code == 204, response.content
    return Issue.objects.get(pk=issue.pk)


@pytest.mark.unit
@pytest.mark.django_db
def test_annulla_puts_the_task_back_exactly_as_it_was(team, video):
    """Segnalazione A of the prova del pezzo 7: Annulla ran the rule of the phase again. DLVV-1 got the delivery of 9
    November instead of 2, and its cover too; a new round of review, the "Visto" gone, "L'esecutore è passato da
    Virginia a Virginia" in the history and a new "Tocca a te". Now: phase, place, executor, delivery, rounds and
    "Visto" as before the closing, no new notice, and in the history only the line of the return."""
    davide, rick = logged_in(video.davide), logged_in(video.rick)
    issue, _ = create(davide, video)
    issue = move(davide, video, issue, "montaggio")
    issue = move(davide, video, issue, "revisione_interna")  # Virginia corrects, Giulia and Rick look
    # A delivery set by hand, far from the one of the rule: never the same day, whatever the date of today.
    by_hand = (issue.target_date or timezone.localdate()) + timedelta(days=37)
    assert davide.patch(
        f"{video.base}/issues/{issue.id}/", {"target_date": by_hand.isoformat()}, format="json"
    ).status_code == 204
    seen = logged_in(video.giulia).post(f"{video.atlante}/issues/{issue.id}/revisioni/", {"azione": "visto"}, format="json")
    assert seen.status_code == 200, seen.content
    issue = Issue.objects.get(pk=issue.pk)
    cover = Issue.objects.get(parent=issue)
    review = InternalReview.objects.get(issue=issue, closed_at__isnull=True)
    was = {
        "due": issue.target_date,
        "cover": cover.target_date,
        "executors": executors(issue),
        "reviews": InternalReview.objects.filter(issue=issue).count(),
        "notices": Notification.objects.filter(entity_identifier=issue.id).count(),
        "rule_lines": IssueActivity.objects.filter(issue=issue, field="atlante_phase").count(),
        "entries": PhaseEntry.objects.filter(issue=issue).count(),
    }
    assert was["due"] == by_hand
    order = issue.sort_order

    issue = move(rick, video, issue, "fatto")
    assert InternalReview.objects.get(pk=review.pk).closed_at is not None  # closing closes the review
    issue = back(rick, video, issue, "revisione_interna", order)

    cover.refresh_from_db()
    assert issue.state_id == video.states["revisione_interna"].id and issue.sort_order == order
    assert issue.target_date == was["due"] and cover.target_date == was["cover"]
    assert executors(issue) == was["executors"]
    assert InternalReview.objects.filter(issue=issue).count() == was["reviews"]
    assert InternalReview.objects.get(pk=review.pk).closed_at is None
    assert ReviewSeen.objects.filter(review=review, reviewer=video.giulia).exists()
    assert Notification.objects.filter(entity_identifier=issue.id).count() == was["notices"]
    assert IssueActivity.objects.filter(issue=issue, field="atlante_phase").count() == was["rule_lines"]
    assert PhaseEntry.objects.filter(issue=issue).count() == was["entries"]
    lines = [line for _, line in history(issue)]
    assert lines[-2].startswith("ha chiuso la task, da Revisione interna.")
    assert lines[-1] == "ha riaperto la task: torna nella fase Revisione interna."


@pytest.mark.unit
@pytest.mark.django_db
def test_annulla_leaves_what_others_did_meanwhile(team, video):
    """Security reviewer, giro 2: Annulla takes back only what the closing did. A notice of the task put off days ago
    that comes back meanwhile stays; a delivery of the cover moved by hand meanwhile stays."""
    davide, rick = logged_in(video.davide), logged_in(video.rick)
    issue, _ = create(davide, video)
    issue = move(davide, video, issue, "montaggio")
    cover = Issue.objects.get(parent=issue)
    order = issue.sort_order
    issue = move(rick, video, issue, "fatto")
    old = Notification.objects.filter(receiver=video.virginia, entity_identifier=issue.id).first()
    assert old is not None  # "Tocca a te" of Montaggio
    # It comes back now from "Rimanda": a new moment, the old birth kept in made_at.
    Notification.objects.filter(pk=old.pk).update(
        created_at=timezone.now(),
        data={**old.data, "atlante": {**old.data.get("atlante", {}), "made_at": old.created_at.isoformat()}},
    )
    moved = (cover.target_date or timezone.localdate()) + timedelta(days=41)  # never the date of the rule
    Issue.objects.filter(pk=cover.pk).update(target_date=moved)  # Giulia moves it by hand
    issue = back(rick, video, issue, "montaggio", order)
    assert Notification.objects.filter(pk=old.pk).exists()
    assert Issue.objects.get(pk=cover.pk).target_date == moved


@pytest.mark.unit
@pytest.mark.django_db
def test_annulla_from_the_clients_phase_keeps_the_approval_as_it_was(team, video):
    """Closed from "Approvazione cliente" while the client has it, then Annulla: the same approval, still waiting for
    the client, not a new one ready to send."""
    davide = logged_in(video.davide)
    issue, _ = create(davide, video)
    covers_done(video, issue)
    issue = move(davide, video, issue, "approvazione_cliente")
    approval = ClientApproval.objects.get(issue=issue)
    ClientApproval.objects.filter(pk=approval.pk).update(status=ClientApproval.WAITING, sent_on=DAY)
    order = issue.sort_order
    issue = move(davide, video, issue, "fatto")
    assert ClientApproval.objects.get(pk=approval.pk).status == ClientApproval.PASSED
    issue = back(davide, video, issue, "approvazione_cliente", order)
    assert list(ClientApproval.objects.filter(issue=issue).values_list("pk", "status")) == [
        (approval.pk, ClientApproval.WAITING)
    ]


@pytest.mark.unit
@pytest.mark.django_db
def test_a_return_by_someone_else_is_not_annulla(team, video, scheduled):
    """Annulla is of who closed: if Davide takes the task back a minute after Giulia closed it, Giulia's part done
    and the notice to who follows stay; the history has both moves (security reviewer, pezzo 7)."""
    issue = move(logged_in(video.giulia), video, scheduled, "fatto")
    issue = move(logged_in(video.davide), video, issue, "pubblicazione")
    assert Notification.objects.filter(receiver=video.edoardo, entity_identifier=issue.id).exists()
    assert PartDone.objects.filter(issue=issue, to_state=video.states["fatto"], member=video.giulia).exists()
    assert history(issue)[-2:] == [
        ("Giulia", "ha chiuso la task, da Schedulato o pubblicato."),
        ("Davide", "ha riaperto la task: torna nella fase Schedulato o pubblicato."),
    ]
    # Segnalazione B of the prova del pezzo 7: reopened, it is to do again for Giulia, not among the ones done today.
    mine, done = giulias_home(team, video)
    assert str(issue.id) in mine and str(issue.id) not in done
    # Into Annullato it is not a reopening: no such line.
    issue = move(logged_in(video.giulia), video, issue, "fatto")
    issue = move(logged_in(video.giulia), video, issue, "annullato")
    assert "ha riaperto" not in history(issue)[-1][1]


@pytest.mark.unit
@pytest.mark.django_db
def test_reopening_days_later_keeps_what_happened(team, video, scheduled):
    """A task reopened long after its closing is not an "Annulla": who follows keeps the notice of the closing."""
    issue = move(logged_in(video.giulia), video, scheduled, "fatto")
    Issue.objects.filter(pk=issue.pk).update(completed_at=timezone.now() - UNDO_WINDOW - timedelta(days=2))
    PartDone.objects.filter(issue=issue).update(created_at=timezone.now() - UNDO_WINDOW - timedelta(days=2))
    issue = move(logged_in(video.davide), video, issue, "pubblicazione")
    assert Notification.objects.filter(receiver=video.edoardo, entity_identifier=issue.id).exists()
    assert PartDone.objects.filter(issue=issue, to_state=video.states["fatto"]).exists()
    assert history(issue)[-1] == ("Davide", "ha riaperto la task: torna nella fase Schedulato o pubblicato.")
    mine, done = giulias_home(team, video)
    assert str(issue.id) in mine and str(issue.id) not in done


@pytest.mark.unit
@pytest.mark.django_db
def test_a_task_reopened_later_by_the_same_person_is_to_do_again(team, video, scheduled):
    """Segnalazione B: whoever reopens it and whenever, a reopened task leaves "Fatte oggi" and is in "Da fare"."""
    giulia = logged_in(video.giulia)
    PartDone.objects.filter(issue=scheduled).update(created_at=timezone.now() - timedelta(days=1))  # Script, yesterday
    issue = move(giulia, video, scheduled, "fatto")
    mine, done = giulias_home(team, video)
    assert str(issue.id) in done and str(issue.id) not in mine
    later = timezone.now() - UNDO_WINDOW - timedelta(minutes=1)
    PhaseEntry.objects.filter(issue=issue).update(created_at=later)
    PartDone.objects.filter(issue=issue, to_state=video.states["fatto"]).update(created_at=later)
    issue = move(giulia, video, issue, "pubblicazione")
    mine, done = giulias_home(team, video)
    from plane.atlante.my_work import person_rows
    assert str(issue.id) in mine and str(issue.id) not in done


@pytest.mark.unit
@pytest.mark.django_db
def test_passa_a_fatto_from_the_sheet_says_the_same_and_writes_one_line(team, video, scheduled):
    """Control 8: "Passa a Fatto" in the sheet gives the same notice; the history has one line, the closing."""
    sheet = logged_in(video.giulia).get(f"{video.atlante}/issues/{scheduled.id}/scheda/").json()
    assert sheet["pass"]["name"] == "Fatto" and sheet["pass"]["closes"] is True  # "ho finito" closes at once
    response = logged_in(video.giulia).post(
        f"{video.atlante}/issues/{scheduled.id}/scheda/", {"azione": "passa"}, format="json"
    )
    assert response.status_code == 200, response.content
    closed = response.json()["closing"]
    assert closed["code"] == f"DLTV-{scheduled.sequence_id}" and closed["in_order"] is True
    issue = Issue.objects.get(pk=scheduled.pk)
    assert issue.state_id == video.states["fatto"].id
    assert history(issue) == [("Giulia", "ha chiuso la task, da Schedulato o pubblicato.")]


@pytest.mark.unit
@pytest.mark.django_db
def test_passa_to_a_phase_that_is_not_fatto_has_no_closing(team, video):
    issue, _ = create(logged_in(video.davide), video)
    issue = move(logged_in(video.davide), video, issue, "montaggio")
    response = logged_in(video.virginia).post(
        f"{video.atlante}/issues/{issue.id}/scheda/", {"azione": "passa"}, format="json"
    )
    assert response.status_code == 200, response.content
    assert "closing" not in response.json()
    assert history(Issue.objects.get(pk=issue.pk))[-1][1] == "ha passato la task alla fase Revisione interna."


@pytest.mark.unit
@pytest.mark.django_db
def test_festeggia_con_faust_is_each_persons_choice(team, video, scheduled):
    """Control 14: Sempre, Nei momenti speciali (at the start), Mai; only one's own."""
    giulia = logged_in(video.giulia)
    assert giulia.get("/api/atlante/preferenze/").json() == {"faust": "speciali"}
    assert giulia.post("/api/atlante/preferenze/", {"faust": "sempre"}, format="json").json() == {"faust": "sempre"}
    assert giulia.post("/api/atlante/preferenze/", {"faust": "festa"}, format="json").status_code == 400
    assert logged_in(video.davide).get("/api/atlante/preferenze/").json() == {"faust": "speciali"}
    assert closing_of(giulia, video, scheduled, "pubblicazione")["faust"] is True
    giulia.post("/api/atlante/preferenze/", {"faust": "mai"}, format="json")
    assert closing_of(giulia, video, scheduled, "pubblicazione")["faust"] is False
    # Not a word: a clear "no", not an error of the server (security reviewer).
    for wrong in (["sempre"], {}, None, 3):
        assert giulia.post("/api/atlante/preferenze/", {"faust": wrong}, format="json").status_code == 400
    # Only one's own choice, whatever else is sent.
    giulia.post("/api/atlante/preferenze/", {"faust": "sempre", "member": str(video.davide.id)}, format="json")
    assert logged_in(video.davide).get("/api/atlante/preferenze/").json() == {"faust": "speciali"}
    assert not PersonPreference.objects.filter(member=video.davide).exists()


@pytest.mark.unit
@pytest.mark.django_db
def test_the_special_moments(team, video, scheduled):
    """ "Nei momenti speciali": the last task of the month in a continuous project (Video), the last open task of a
    project with an end, the last task the person had for today."""
    giulia = logged_in(video.giulia)
    davide = logged_in(video.davide)
    Issue.objects.filter(pk=scheduled.pk).update(target_date=DAY + timedelta(days=2))  # not today
    other, _ = create(davide, video, name="Altro reel", target_date=(DAY + timedelta(days=15)).isoformat())
    covers_done(video, other)
    with mock.patch("plane.atlante.closing.today", return_value=DAY):
        # Video: another task due this month is still open.
        assert closing_of(giulia, video, scheduled, "pubblicazione")["faust"] is False
        other = move(davide, video, other, "fatto")
        assert closing_of(giulia, video, scheduled, "pubblicazione")["faust"] is True
        # A project with an end (Brand): the last open task, whatever the month.
        ProjectTemplate.objects.filter(project=video.project).update(template="brand")
        assert closing_of(giulia, video, scheduled, "pubblicazione")["faust"] is True
        third, _ = create(davide, video, name="Terzo lavoro")
        covers_done(video, third)
        assert closing_of(giulia, video, scheduled, "pubblicazione")["faust"] is False
        # The last one Giulia had for today, while the project has more to do.
        Issue.objects.filter(pk=scheduled.pk).update(target_date=DAY)
        assert closing_of(giulia, video, scheduled, "pubblicazione")["faust"] is True


@pytest.mark.unit
@pytest.mark.django_db
def test_only_the_team_of_the_project_asks_and_only_its_phases(team, video, scheduled):
    """The guest and who is outside get nothing; phases of another project, or an arrival that is not Fatto, no."""
    url = f"{video.atlante}/issues/{scheduled.id}/chiusura/"
    states = video.states
    good = f"?da={states['pubblicazione'].id}&a={states['fatto'].id}"
    assert logged_in(team.estraneo).get(url + good).status_code in (403, 404)
    assert logged_in(team.ospite).get(url + good).status_code == 403
    assert logged_in(team.admin).get(url + good).status_code == 200
    # Taken out of the project: nothing any more.
    ProjectMember.objects.filter(project=video.project, member=video.virginia).update(is_active=False)
    assert logged_in(video.virginia).get(url + good).status_code == 403
    giulia = logged_in(video.giulia)
    assert giulia.get(url + f"?da={states['pubblicazione'].id}&a={states['montaggio'].id}").status_code == 400
    assert giulia.get(url + "?da=niente&a=niente").status_code == 400
    with impersonate(video.davide):
        assert giulia.get(url + f"?da={team.ws.id}&a={states['fatto'].id}").status_code == 400
