# Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""The notices (compito 03, pezzo 5; docs/proposta-notifiche.md): only the useful ones, in Italian, each with its type
and client; the page with the sentences, the tabs, the filters and the notices put off."""

import json
import time
from datetime import date, timedelta
from importlib import import_module
from unittest import mock

import pytest
from crum import impersonate
from django.apps import apps
from django.core.serializers.json import DjangoJSONEncoder
from django.utils import timezone

from plane.atlante import example_day
from plane.atlante.home import home_payload
from plane.atlante.my_work import ROME
from plane.atlante.notices import AUTO_FOLLOW, comment_words, from_plane
from plane.atlante.phases import as_on, person_name
from plane.atlante.tests.conftest import create, logged_in, move
from plane.app.serializers import IssueActivitySerializer
from plane.bgtasks.notification_task import notifications as plane_notifications
from plane.db.models import Issue, IssueActivity, IssueComment, IssueSubscriber, Notification, ProjectMember

TUESDAY = date(2026, 10, 27)
BASE = "/api/atlante/workspaces/spazio-prova"


def kinds(person, issue=None):
    found = Notification.objects.filter(receiver=person)
    if issue is not None:
        found = found.filter(entity_identifier=issue.id)
    return sorted(n.data.get("atlante", {}).get("kind") for n in found)


def plane_notice(issue, receiver, field, sender="in_app:issue_activities:subscribed", new_identifier=None):
    return Notification(
        workspace_id=issue.workspace_id,
        project_id=issue.project_id,
        receiver_id=receiver.id,
        sender=sender,
        entity_identifier=issue.id,
        entity_name="issue",
        data={"issue": {"id": str(issue.id)}, "issue_activity": {"field": field, "new_identifier": new_identifier}},
    )


@pytest.mark.unit
@pytest.mark.django_db
def test_of_plane_only_the_mentions_and_ti_ha_assegnato_stay(team, video):
    issue, _ = create(logged_in(video.davide), video)
    giulia, virginia = video.giulia, video.virginia
    plane = [
        plane_notice(issue, giulia, "state"),
        plane_notice(issue, giulia, "priority"),
        plane_notice(issue, giulia, "comment"),
        plane_notice(issue, giulia, "labels"),
        plane_notice(issue, giulia, "comment", sender="in_app:issue_activities:mentioned"),
        plane_notice(issue, virginia, "assignees", new_identifier=str(virginia.id)),
        plane_notice(issue, giulia, "assignees", new_identifier=str(virginia.id)),
    ]
    kept, mails = from_plane(issue, plane, ["una mail"])

    assert [(n.receiver_id, n.data["atlante"]["kind"]) for n in kept] == [
        (giulia.id, "menzione"),
        (virginia.id, "tocca_a_te"),
    ]
    assert mails == []  # no mail until the 0.9
    assert AUTO_FOLLOW is False  # who follows a task is who pressed "Segui"


def plane_tells(issue, actor, *assigned_people, removed=()):
    """Plane's own notification task, run as its worker does after someone changed the executors by hand: the lines
    of the history first, then the task with those lines."""
    lines = [
        IssueActivity.objects.create(
            issue=issue,
            project_id=issue.project_id,
            workspace_id=issue.workspace_id,
            actor=actor,
            verb="updated",
            field="assignees",
            new_value=person.display_name,
            new_identifier=person.id,
            comment="added assignee",
        )
        for person in assigned_people
    ] + [
        IssueActivity.objects.create(
            issue=issue,
            project_id=issue.project_id,
            workspace_id=issue.workspace_id,
            actor=actor,
            verb="updated",
            field="assignees",
            old_value=person.display_name,
            old_identifier=person.id,
            comment="removed assignee",
        )
        for person in removed
    ]
    plane_notifications(
        type="issue.activity.updated",
        issue_id=str(issue.id),
        project_id=str(issue.project_id),
        actor_id=str(actor.id),
        subscriber=True,
        issue_activities_created=json.dumps(IssueActivitySerializer(lines, many=True).data, cls=DjangoJSONEncoder),
        requested_data=json.dumps({"assignee_ids": [str(person.id) for person in assigned_people]}),
        current_instance=json.dumps({"assignee_ids": []}),
    )


@pytest.mark.contract
@pytest.mark.django_db
def test_who_is_assigned_by_hand_is_told_also_without_following_the_task(team, video):
    """Test of 10 November, grave: the reel comes back "Da assegnare" after the client's changes, Rick gives it to
    Virginia with "Assegna" and Virginia got nothing, in Notifiche and in "Ti chiedono". Plane tells only who
    follows a task, and since the pezzo 5 who is assigned does not follow it by themselves. Now "ti ha assegnato"
    is made by Atlante: type "Tocca a te", counted in "Ti chiedono"."""
    issue, _ = create(logged_in(video.davide), video)
    virginia, giulia, rick = video.virginia, video.giulia, video.rick
    assert not IssueSubscriber.objects.filter(issue=issue, subscriber=virginia).exists()
    Notification.objects.filter(entity_identifier=issue.id).delete()

    plane_tells(issue, rick, virginia)

    (notice,) = Notification.objects.filter(receiver=virginia, entity_identifier=issue.id)
    assert notice.data["atlante"]["kind"] == "tocca_a_te" and notice.triggered_by_id == rick.id
    assert notice.data["issue_activity"]["field"] == "assignees"
    assert notice.data["issue_activity"]["new_identifier"] == str(virginia.id)
    assert notice.title == f"Rick ti ha assegnato {issue.name}."
    assert not IssueSubscriber.objects.filter(issue=issue, subscriber=virginia).exists()  # still only with "Segui"
    # Nobody else is told, and who assigns the task to themselves neither.
    assert not Notification.objects.filter(entity_identifier=issue.id).exclude(receiver=virginia).exists()
    plane_tells(issue, giulia, giulia, removed=[virginia])
    assert Notification.objects.filter(entity_identifier=issue.id).count() == 1

    # In the Home of Virginia it is among "Ti chiedono", and in the page Notifiche it reads as before.
    asks = logged_in(virginia).get(f"{BASE}/home/").data["ti_chiedono"]
    assert [ask["issue_id"] for ask in asks["rows"]] == [str(issue.id)]
    page = logged_in(virginia).get(f"{BASE}/notifiche/").data
    (row,) = [row for row in page["rows"] if row["issue"]["id"] == str(issue.id)]
    assert row["kind"] == "tocca_a_te" and row["text"][0][0] == "Rick ti ha assegnato "

    # Security reviewer, 10 November: never to who is no more in the project, to a guest, or for a line of the
    # history of another task (a relation between two tasks).
    edoardo, guest = video.edoardo, team.ospite
    ProjectMember.objects.filter(project=issue.project, member=edoardo).update(is_active=False)
    assert ProjectMember.objects.filter(project=issue.project, member=guest, role=5, is_active=True).exists()
    plane_tells(issue, rick, edoardo, guest)
    assert not Notification.objects.filter(
        receiver__in=[edoardo, guest], entity_identifier=issue.id, data__issue_activity__field="assignees"
    ).exists()
    elsewhere, _ = create(logged_in(video.davide), video, name="Altro reel")
    Notification.objects.filter(entity_identifier=elsewhere.id).delete()
    line = IssueActivity.objects.create(
        issue=elsewhere,
        project_id=elsewhere.project_id,
        workspace_id=elsewhere.workspace_id,
        actor=rick,
        verb="updated",
        field="assignees",
        new_identifier=video.davide.id,
    )
    plane_notifications(
        type="issue.activity.updated",
        issue_id=str(issue.id),
        project_id=str(issue.project_id),
        actor_id=str(rick.id),
        subscriber=True,
        issue_activities_created=json.dumps(IssueActivitySerializer([line], many=True).data, cls=DjangoJSONEncoder),
        requested_data=json.dumps({}),
        current_instance=json.dumps({}),
    )
    assert not Notification.objects.filter(receiver=video.davide, data__issue_activity__field="assignees").exists()
    # An error of Atlante's part never takes away Plane's own notices.
    with mock.patch("plane.atlante.notices.assigned", side_effect=RuntimeError("guasto")):
        kept, _ = from_plane(
            issue, [plane_notice(issue, giulia, "comment", sender="in_app:issue_activities:mentioned")], [], [], rick.id
        )
    assert [n.receiver_id for n in kept] == [giulia.id]

    # Who follows the task got Plane's own notice: one notice, never two.
    other, _ = create(logged_in(video.davide), video, name="Secondo reel")
    Notification.objects.filter(entity_identifier=other.id).delete()
    IssueSubscriber.objects.create(
        issue=other, subscriber=virginia, project_id=other.project_id, workspace_id=other.workspace_id
    )
    plane_tells(other, rick, virginia)
    assert Notification.objects.filter(receiver=virginia, entity_identifier=other.id).count() == 1


@pytest.mark.unit
@pytest.mark.django_db
def test_a_comment_to_who_executes_the_responsible_who_follows_and_who_wrote(team, video):
    issue, _ = create(logged_in(video.davide), video)
    issue = move(logged_in(video.davide), video, issue, "montaggio")  # Virginia edits
    IssueSubscriber.objects.create(issue=issue, subscriber=video.edoardo, project=video.project)
    IssueComment.objects.create(issue=issue, project=video.project, actor=video.rick, comment_html="<p>Prima</p>")
    Notification.objects.all().delete()

    with impersonate(video.giulia):
        IssueComment.objects.create(
            issue=issue, project=video.project, actor=video.giulia, comment_html="<p>Ho aggiunto i due caroselli</p>"
        )

    for person in (video.virginia, video.davide, video.edoardo, video.rick):
        assert kinds(person, issue) == ["commento"], person.first_name
    assert kinds(video.giulia, issue) == []  # the author
    assert kinds(video.daniele, issue) == []  # no part, does not follow, did not write
    notice = Notification.objects.get(receiver=video.virginia, entity_identifier=issue.id)
    assert notice.triggered_by == video.giulia and notice.data["issue_activity"]["issue_comment"]


@pytest.mark.unit
@pytest.mark.django_db
def test_a_delivery_moved_by_someone_else_reaches_who_executes(team, video):
    issue, _ = create(logged_in(video.davide), video)
    issue = move(logged_in(video.davide), video, issue, "montaggio")
    Notification.objects.all().delete()

    # Counted from the delivery Atlante gave by itself, so it is a real move on any day the test runs: with a
    # fixed day (20 November 2026) the test failed on 11 November, when the Standard delivery was that same day.
    moved = (issue.target_date or timezone.localdate()) + timedelta(days=3)
    with impersonate(video.davide):
        issue.target_date = moved
        issue.save()
    notice = Notification.objects.get(receiver=video.virginia, entity_identifier=issue.id)
    assert notice.data["atlante"]["kind"] == "consegna_spostata"
    assert notice.data["issue_activity"]["new_value"] == moved.isoformat()

    # Moved by herself: nothing.
    with impersonate(video.virginia):
        issue = Issue.objects.get(pk=issue.pk)
        issue.target_date = moved + timedelta(days=1)
        issue.save()
    assert Notification.objects.filter(receiver=video.virginia).count() == 1
    # The priority by someone else: nothing to nobody (controllo 3).
    with impersonate(video.davide):
        issue = Issue.objects.get(pk=issue.pk)
        issue.priority = "urgent"
        issue.save()
    assert Notification.objects.filter(data__atlante__kind="consegna_spostata").count() == 1


@pytest.mark.unit
@pytest.mark.django_db
def test_closed_in_fatto_to_who_pressed_segui(team, video):
    issue, _ = create(logged_in(video.davide), video)
    issue = move(logged_in(video.davide), video, issue, "montaggio")
    IssueSubscriber.objects.create(issue=issue, subscriber=video.edoardo, project=video.project)
    Notification.objects.all().delete()

    with impersonate(video.davide):
        issue.state = video.states["fatto"]
        issue.save()

    assert kinds(video.edoardo, issue) == ["chiusa"]
    assert kinds(video.giulia, issue) == []


@pytest.fixture
def day(team):
    people = example_day.build(team.ws, TUESDAY)
    with as_on(TUESDAY):
        yield people


@pytest.mark.unit
@pytest.mark.django_db
def test_the_page_of_virginia(team, day):
    client = logged_in(day["virginia"])
    page = client.get(f"{BASE}/notifiche/").json()
    rows = page["rows"]

    assert {row["kind"] for row in rows} >= {"tocca_a_te", "correzioni", "menzione"}
    mention = next(row for row in rows if row["kind"] == "menzione")
    assert mention["text"][1][1] == "b" and mention["text"][0][0].endswith(" ti ha scritto in ")
    assert mention["open"]["section"] == "commenti"
    # The numbers of the tabs are the unread rows, one per task and per day (Rick, 4 November); the menu the same.
    unread_rows = {(row["issue"]["id"], row["day"]) for row in rows if not row["read"]}
    assert page["counts"]["tutte"] == len(unread_rows) and page["counts"]["menzioni"] == 1
    assert client.get(f"{BASE}/notifiche/conto/").json() == page["counts"]
    assert all(row["client_id"] for row in rows)
    # The tab Menzioni, the filter by type and by client.
    assert [r["kind"] for r in client.get(f"{BASE}/notifiche/?scheda=menzioni").json()["rows"]] == ["menzione"]
    only = client.get(f"{BASE}/notifiche/?tipi=correzioni").json()["rows"]
    assert {row["kind"] for row in only} == {"correzioni"}
    first_client = rows[0]["client_id"]
    by_client = client.get(f"{BASE}/notifiche/?clienti={first_client}").json()["rows"]
    assert by_client and {row["client_id"] for row in by_client} == {first_client}
    assert client.get(f"{BASE}/notifiche/?tipi=niente").status_code == 400


@pytest.mark.unit
@pytest.mark.django_db
def test_put_off_comes_back_and_mark_all_read(team, day):
    virginia = day["virginia"]
    client = logged_in(virginia)
    notice = Notification.objects.filter(receiver=virginia, data__atlante__kind="menzione").first()
    Notification.objects.filter(pk=notice.pk).update(snoozed_till=timezone.now() + timedelta(days=1))

    page = client.get(f"{BASE}/notifiche/").json()
    assert str(notice.id) not in {row["id"] for row in page["rows"]}
    put_off = client.get(f"{BASE}/notifiche/?stato=rimandate").json()["rows"]
    assert [row["id"] for row in put_off] == [str(notice.id)] and put_off[0]["until"].startswith("Fino a ")
    assert page["counts"]["menzioni"] == 0

    # Its time has come: back in the list.
    Notification.objects.filter(pk=notice.pk).update(snoozed_till=timezone.now() - timedelta(minutes=1))
    assert str(notice.id) in {row["id"] for row in client.get(f"{BASE}/notifiche/").json()["rows"]}

    assert client.post(f"{BASE}/notifiche/lette/", {"scheda": "tutte"}, format="json").json()["lette"] >= 1
    assert client.get(f"{BASE}/notifiche/").json()["counts"] == {"tutte": 0, "menzioni": 0}


@pytest.mark.unit
@pytest.mark.django_db
@pytest.mark.parametrize("put_off_for", [timedelta(days=1), timedelta(days=7)])
def test_a_notice_put_off_comes_back_at_the_top_to_read(team, day, put_off_for):
    """Rick's choice of 5 November 2026 (riprova del pezzo 6): a notice put off comes back, whatever the time chosen,
    at the top among the ones of that day, unread, with the dot, counted in the entry Notifiche and in the tabs;
    Rimandate stays empty. Before, it came back already read at its old place, under "Prima"."""
    virginia = day["virginia"]
    client = logged_in(virginia)
    oldest = Notification.objects.filter(receiver=virginia, data__atlante__has_key="kind").order_by("created_at")[0]
    made = oldest.created_at
    # Read, then put off: what Virginia did with "Tocca a te: Reel dietro le quinte".
    Notification.objects.filter(pk=oldest.pk).update(read_at=timezone.now(), snoozed_till=timezone.now() + put_off_for)
    before = client.get(f"{BASE}/notifiche/conto/").json()
    assert str(oldest.id) not in {row["id"] for row in client.get(f"{BASE}/notifiche/").json()["rows"]}

    # Its time has come: now, after every notice the example day made.
    back = timezone.now()
    Notification.objects.filter(pk=oldest.pk).update(snoozed_till=back)
    assert client.get(f"{BASE}/notifiche/conto/").json()["tutte"] == before["tutte"] + 1
    rows = client.get(f"{BASE}/notifiche/").json()["rows"]
    assert rows[0]["id"] == str(oldest.id)
    assert rows[0]["read"] is False and rows[0]["snoozed_till"] is None
    assert rows[0]["day"] == back.astimezone(ROME).date().isoformat()
    assert str(oldest.id) in {row["id"] for row in client.get(f"{BASE}/notifiche/?stato=non_lette").json()["rows"]}
    assert client.get(f"{BASE}/notifiche/?stato=rimandate").json()["rows"] == []
    again = Notification.objects.get(pk=oldest.pk)
    # At the moment it came back; the moment it was made is kept.
    assert again.created_at == back and again.data["atlante"]["made_at"] == made.isoformat()
    assert again.data["atlante"]["kind"] == oldest.data["atlante"]["kind"]

    # A second look changes nothing; opening it reads it, and it stays at its place.
    assert client.get(f"{BASE}/notifiche/").json()["rows"][0]["id"] == str(oldest.id)
    client.post(f"{BASE}/notifiche/lette/", {"ids": [str(oldest.id)]}, format="json")
    assert client.get(f"{BASE}/notifiche/conto/").json()["tutte"] == before["tutte"]
    assert Notification.objects.get(pk=oldest.pk).created_at == back


@pytest.mark.unit
@pytest.mark.django_db
def test_a_notice_put_off_never_comes_back_before_it_was_made(team, day):
    """Plane's address takes any day, also one already gone (security reviewer, giro 3): the notice comes back to
    read, but never with a moment earlier than when it was made."""
    virginia = day["virginia"]
    newest = Notification.objects.filter(receiver=virginia, data__atlante__has_key="kind").latest("created_at")
    made = newest.created_at
    Notification.objects.filter(pk=newest.pk).update(read_at=timezone.now(), snoozed_till=made - timedelta(days=400))
    logged_in(virginia).get(f"{BASE}/notifiche/conto/")
    again = Notification.objects.get(pk=newest.pk)
    assert again.created_at == made and again.read_at is None and again.snoozed_till is None


@pytest.mark.unit
@pytest.mark.django_db
def test_a_notice_put_off_and_archived_stays_archived(team, day):
    virginia = day["virginia"]
    notice = Notification.objects.filter(receiver=virginia, data__atlante__has_key="kind").latest("created_at")
    made, archived = notice.created_at, timezone.now()
    Notification.objects.filter(pk=notice.pk).update(
        read_at=archived, archived_at=archived, snoozed_till=timezone.now() - timedelta(minutes=1)
    )
    logged_in(virginia).get(f"{BASE}/notifiche/")
    again = Notification.objects.get(pk=notice.pk)
    assert (again.created_at, again.read_at, again.archived_at, again.snoozed_till) == (made, archived, archived, None)


@pytest.mark.unit
@pytest.mark.django_db
def test_a_notice_put_off_leaves_ti_chiedono_until_it_comes_back(team, day):
    """The Home follows the same rule: a notice put off is not in "Ti chiedono", and comes back on top, to read."""
    virginia = day["virginia"]
    first = home_payload(team.ws, virginia, TUESDAY)["ti_chiedono"]
    # "Elena ti ha scritto in Montaggio stories evento", the newest.
    mention = Notification.objects.get(pk=first["rows"][0]["id"])

    Notification.objects.filter(pk=mention.pk).update(snoozed_till=timezone.now() + timedelta(days=1))
    put_off = home_payload(team.ws, virginia, TUESDAY)["ti_chiedono"]
    assert put_off["count"] == first["count"] - 1
    assert str(mention.id) not in {row["id"] for row in put_off["rows"]}

    Notification.objects.filter(pk=mention.pk).update(snoozed_till=timezone.now() - timedelta(minutes=1))
    back = home_payload(team.ws, virginia, TUESDAY)["ti_chiedono"]
    assert back["count"] == first["count"] and back["rows"][0]["id"] == str(mention.id)


@pytest.mark.unit
@pytest.mark.django_db
def test_the_delivery_after_the_publication_reaches_the_responsible_whatever_moved(team, video):
    """A new phase, the Pubblicazione moved, the delivery moved by hand (Rick's tests of 1 November, BTMS-1, and of the
    pezzo 5, BTMS-4): the responsible of the task (Davide, the account) is told, and the history writes it."""
    issue, _ = create(logged_in(video.davide), video)
    # Girato, not In montaggio: since 23 November In montaggio ends at the latest the working day before the
    # publication by itself (test_fine05_percorso_modelli), so there the delivery never stays after it.
    issue = move(logged_in(video.davide), video, issue, "girato")
    giulia, davide = logged_in(video.giulia), logged_in(video.davide)

    def delivery(client, day):
        response = client.patch(f"{video.base}/issues/{issue.id}/", {"target_date": day}, format="json")
        assert response.status_code == 204, response.content

    def publication(client, day):
        response = client.patch(f"{video.atlante}/issues/{issue.id}/scelte/", {"pubblicazione": day}, format="json")
        assert response.status_code == 200, response.content

    def told():
        return list(
            Notification.objects.filter(receiver=video.davide, data__issue_activity__field="atlante_after_publication")
        )

    delivery(giulia, "2026-11-20")
    publication(giulia, "2026-11-25")
    Notification.objects.all().delete()

    # The Pubblicazione moved before the delivery.
    publication(giulia, "2026-11-18")
    assert len(told()) == 1 and told()[0].data["atlante"]["kind"] == "consegna_spostata"
    assert told()[0].data["issue_activity"]["new_value"] == "18 novembre 2026"
    assert IssueActivity.objects.filter(issue=issue, comment__contains="è dopo la Pubblicazione").count() == 1
    # Already after: the Pubblicazione moved again tells it again (BTMS-4); only the delivery further, nothing new.
    publication(giulia, "2026-11-17")
    assert len(told()) == 2
    delivery(giulia, "2026-11-24")
    assert len(told()) == 2

    # Back before, then the delivery moved by hand after the Pubblicazione.
    delivery(giulia, "2026-11-16")
    assert len(told()) == 2
    delivery(giulia, "2026-11-19")
    assert len(told()) == 3

    # Moved by the responsible himself: nothing to him.
    publication(davide, "2026-11-10")
    assert len(told()) == 3


@pytest.mark.unit
@pytest.mark.django_db
def test_a_row_is_read_all_together_and_counts_one(team, video):
    """Rick's test of the pezzo 5: three comments on the same task and day are one row; opening it reads all three
    and the number goes down by one. Only one's own notices can be read."""
    issue, _ = create(logged_in(video.davide), video)
    issue = move(logged_in(video.davide), video, issue, "montaggio")  # Virginia edits
    IssueSubscriber.objects.create(issue=issue, subscriber=video.edoardo, project=video.project)  # Edoardo's too
    Notification.objects.all().delete()
    comment = {"issue": issue, "project": video.project, "actor": video.davide}
    for words in ("uno", "due", "tre"):
        with impersonate(video.davide):
            IssueComment.objects.create(**comment, comment_html=f"<p>{words}</p>")
    virginia = logged_in(video.virginia)
    base = f"/api/atlante/workspaces/{video.project.workspace.slug}"
    assert virginia.get(f"{base}/notifiche/conto/").json()["tutte"] == 1
    mine = [str(pk) for pk in Notification.objects.filter(receiver=video.virginia).values_list("id", flat=True)]
    others = [str(pk) for pk in Notification.objects.exclude(receiver=video.virginia).values_list("id", flat=True)]
    assert len(mine) == 3 and others

    assert virginia.post(f"{base}/notifiche/lette/", {"ids": mine + others}, format="json").json()["lette"] == 3
    assert virginia.get(f"{base}/notifiche/conto/").json()["tutte"] == 0
    assert not Notification.objects.filter(pk__in=others, read_at__isnull=False).exists()
    assert virginia.post(f"{base}/notifiche/lette/", {"ids": ["niente"]}, format="json").status_code == 400


@pytest.mark.unit
@pytest.mark.django_db
def test_a_row_put_off_comes_back_with_its_last_comment(team, video):
    """Segnalazione D of the riprova breve del pezzo 6: a row with two comments, put off and come back, shows the last
    comment, as before; it showed the first one until opened, because the two came back at the same moment."""
    issue, _ = create(logged_in(video.davide), video)
    issue = move(logged_in(video.davide), video, issue, "montaggio")  # Virginia edits
    Notification.objects.all().delete()
    comment = {"issue": issue, "project": video.project, "actor": video.davide}
    for words in ("Giulia fuori dal progetto", "Giulia di nuovo nel progetto"):
        with impersonate(video.davide):
            IssueComment.objects.create(**comment, comment_html=f"<p>{words}</p>")
    virginia = logged_in(video.virginia)
    base = f"/api/atlante/workspaces/{video.project.workspace.slug}"
    first, last = Notification.objects.filter(receiver=video.virginia).order_by("created_at")
    assert virginia.get(f"{base}/notifiche/").json()["rows"][0]["id"] == str(last.id)

    # "Rimanda, 3 giorni" puts off the whole row: the same moment for both.
    mine = Notification.objects.filter(receiver=video.virginia)
    mine.update(read_at=timezone.now(), snoozed_till=timezone.now() + timedelta(days=3))
    assert virginia.get(f"{base}/notifiche/").json()["rows"] == []
    mine.update(snoozed_till=timezone.now())

    rows = virginia.get(f"{base}/notifiche/").json()["rows"]
    assert [row["id"] for row in rows] == [str(last.id), str(first.id)]
    first.refresh_from_db()
    last.refresh_from_db()
    assert last.created_at > first.created_at and first.read_at is None and last.read_at is None

    # Segnalazione C of the prova del pezzo 7: a row that had already come back before the correction, with the two
    # notices at the same moment, comes back again with its last comment: the order is the one they were made in.
    same = timezone.now() - timedelta(hours=1)
    Notification.objects.filter(pk=first.pk).update(created_at=same, data={**first.data, "atlante": {**first.data["atlante"], "made_at": (same - timedelta(minutes=2)).isoformat()}})
    Notification.objects.filter(pk=last.pk).update(created_at=same, data={**last.data, "atlante": {**last.data["atlante"], "made_at": same.isoformat()}})
    mine.update(snoozed_till=timezone.now() + timedelta(days=3))
    mine.update(snoozed_till=timezone.now())
    rows = virginia.get(f"{base}/notifiche/").json()["rows"]
    assert [row["id"] for row in rows] == [str(last.id), str(first.id)]


@pytest.mark.unit
@pytest.mark.django_db
def test_the_mentioned_name_stays_in_the_notice(team, video):
    """ "Ciao @Virginia Prova controlli tu?": the name stays in the words of the notice (Rick's test of the pezzo 5)."""
    issue, _ = create(logged_in(video.davide), video)
    issue = move(logged_in(video.davide), video, issue, "montaggio")
    IssueSubscriber.objects.create(issue=issue, subscriber=video.edoardo, project=video.project)
    Notification.objects.all().delete()
    mention = (
        f'<p>Ciao <mention-component id="m1" entity_identifier="{video.virginia.id}" entity_name="user_mention">'
        "</mention-component> controlli tu il montaggio?</p>"
    )
    words = f"Ciao @{person_name(video.virginia)} controlli tu il montaggio?"
    assert comment_words(mention, video.project.workspace_id) == words
    with impersonate(video.davide):
        IssueComment.objects.create(issue=issue, project=video.project, actor=video.davide, comment_html=mention)
    notice = Notification.objects.get(receiver=video.edoardo, data__atlante__kind="commento")
    assert notice.data["issue_activity"]["issue_comment"] == words


@pytest.mark.unit
@pytest.mark.django_db
def test_the_history_writes_the_name_once(team, video):
    """The lines already written: "Virginia Prova Virginia Prova ha passato la task..." loses the name the history
    writes in front (Rick's test of the pezzo 5), and "Data di pubblicazione" becomes "Pubblicazione"."""
    issue, _ = create(logged_in(video.davide), video)
    line = {"issue": issue, "project": video.project, "workspace": video.project.workspace, "field": "atlante_task"}
    name = person_name(video.virginia)
    passed = IssueActivity.objects.create(
        **line, actor=video.virginia, comment=f"{name} ha passato la task alla fase Revisione interna."
    )
    seen = IssueActivity.objects.create(
        **line, actor=video.virginia, comment=f"Visto: {name} ha guardato il lavoro (revisione interna, giro 1)."
    )
    date_line = IssueActivity.objects.create(**line, actor=video.davide, comment="Data di pubblicazione: 5 nov 2026.")
    other = IssueActivity.objects.create(**line, actor=video.davide, comment=f"{name} ha passato la task a Davide.")

    import_module("plane.atlante.migrations.0017_storico_senza_nome_doppio").history_without_the_name_twice(apps, None)

    for activity, text in (
        (passed, "ha passato la task alla fase Revisione interna."),
        (seen, "ha segnato visto: ha guardato il lavoro (revisione interna, giro 1)."),  # an old line, as written
        (date_line, "Pubblicazione: 5 nov 2026."),
        (other, f"{name} ha passato la task a Davide."),  # not the name of who wrote it: as it was
    ):
        activity.refresh_from_db()
        assert activity.comment == text


@pytest.mark.unit
@pytest.mark.django_db
def test_who_is_taken_out_gets_no_notices_and_put_back_gets_them_again(team, video):
    """zeta3-progetti#81, found by the security reviewer: Edoardo follows the task and wrote there, then the admin
    takes him out of the project, as in the settings. He keeps his "Segui" and his comment, but a new comment tells
    him nothing. Put back with the same role, the next comment reaches him again (second test of the pezzo 5)."""
    issue, _ = create(logged_in(video.davide), video)
    issue = move(logged_in(video.davide), video, issue, "montaggio")
    IssueSubscriber.objects.create(issue=issue, subscriber=video.edoardo, project=video.project)
    IssueComment.objects.create(issue=issue, project=video.project, actor=video.edoardo, comment_html="<p>Prima</p>")
    admin = logged_in(team.admin)
    membership = ProjectMember.objects.get(project=video.project, member=video.edoardo)
    assert admin.delete(f"{video.base}/members/{membership.id}/").status_code == 204
    Notification.objects.all().delete()

    with impersonate(video.giulia):
        IssueComment.objects.create(issue=issue, project=video.project, actor=video.giulia, comment_html="<p>Fuori</p>")

    assert kinds(video.edoardo, issue) == []
    assert kinds(video.virginia, issue) == ["commento"]

    again = admin.post(
        f"{video.base}/members/", {"members": [{"member_id": str(video.edoardo.id), "role": 15}]}, format="json"
    )
    assert again.status_code == 201, again.content
    assert ProjectMember.objects.filter(project=video.project, member=video.edoardo, is_active=True).count() == 1
    with impersonate(video.giulia):
        IssueComment.objects.create(
            issue=issue, project=video.project, actor=video.giulia, comment_html="<p>Dentro</p>"
        )

    assert kinds(video.edoardo, issue) == ["commento"]
    notice = Notification.objects.get(receiver=video.edoardo)
    assert notice.data["issue_activity"]["issue_comment"] == "Dentro"


@pytest.mark.unit
@pytest.mark.django_db
def test_the_comment_notices_already_written_get_the_mentioned_name(team, video):
    """Second test of the pezzo 5: Alessandra's notice of 3 November, written before the name stayed, read «Ciao
    controlli tu il montaggio?». The migration reads it again from its comment; the others stay as they are."""
    issue, _ = create(logged_in(video.davide), video)
    issue = move(logged_in(video.davide), video, issue, "montaggio")
    IssueSubscriber.objects.create(issue=issue, subscriber=video.edoardo, project=video.project)
    mention = (
        f'<p>Ciao <mention-component id="m1" entity_identifier="{video.virginia.id}" entity_name="user_mention">'
        "</mention-component> controlli tu il montaggio?</p>"
    )
    Notification.objects.all().delete()
    with impersonate(video.davide):
        IssueComment.objects.create(issue=issue, project=video.project, actor=video.davide, comment_html=mention)
        IssueComment.objects.create(issue=issue, project=video.project, actor=video.davide, comment_html="<p>Ok</p>")
    comments = Notification.objects.filter(receiver=video.edoardo, data__atlante__kind="commento")
    mentioned, plain = comments.order_by("created_at")
    old = "Ciao   controlli tu il montaggio?"
    mentioned.title = old
    mentioned.data["issue_activity"].update({"issue_comment": old, "new_value": old})
    mentioned.save()

    import_module("plane.atlante.migrations.0018_avvisi_commento_con_nome").comment_notices_with_the_name(apps, None)

    words = f"Ciao @{person_name(video.virginia)} controlli tu il montaggio?"
    mentioned.refresh_from_db()
    assert mentioned.title == words
    assert mentioned.data["issue_activity"]["issue_comment"] == words
    assert mentioned.data["issue_activity"]["new_value"] == words
    plain.refresh_from_db()
    assert plain.data["issue_activity"]["issue_comment"] == "Ok"


@pytest.mark.unit
@pytest.mark.django_db
def test_the_migration_leaves_edited_comments_and_people_taken_out(team, video):
    """The security reviewer, 4 November: the migration writes the name only when the comment still says what the
    notice says, and only for who is still in the project; an edited comment or a person taken out keep the notice
    as it was, so nobody reads through it words they were never told."""
    issue, _ = create(logged_in(video.davide), video)
    issue = move(logged_in(video.davide), video, issue, "montaggio")
    for person in (video.edoardo, video.rick):
        IssueSubscriber.objects.create(issue=issue, subscriber=person, project=video.project)
    mention = (
        f'<p>Ciao <mention-component id="m1" entity_identifier="{video.virginia.id}" entity_name="user_mention">'
        "</mention-component> controlli tu il montaggio?</p>"
    )
    Notification.objects.all().delete()
    with impersonate(video.davide):
        comment = IssueComment.objects.create(
            issue=issue, project=video.project, actor=video.davide, comment_html=mention
        )
    old = "Ciao   controlli tu il montaggio?"
    for notice in Notification.objects.filter(data__atlante__kind="commento"):
        notice.title = old
        notice.data["issue_activity"].update({"issue_comment": old, "new_value": old})
        notice.save()
    ProjectMember.objects.filter(project=video.project, member=video.rick).update(is_active=False)
    migrate = import_module("plane.atlante.migrations.0018_avvisi_commento_con_nome").comment_notices_with_the_name

    IssueComment.objects.filter(pk=comment.pk).update(comment_html=mention.replace("montaggio?", "montaggio? Segreto"))
    migrate(apps, None)
    for person in (video.edoardo, video.rick):
        assert Notification.objects.get(receiver=person).data["issue_activity"]["issue_comment"] == old

    IssueComment.objects.filter(pk=comment.pk).update(comment_html=mention)
    migrate(apps, None)
    words = f"Ciao @{person_name(video.virginia)} controlli tu il montaggio?"
    assert Notification.objects.get(receiver=video.edoardo).data["issue_activity"]["issue_comment"] == words
    assert Notification.objects.get(receiver=video.rick).data["issue_activity"]["issue_comment"] == old


@pytest.mark.unit
@pytest.mark.django_db
def test_a_mention_of_someone_from_another_workspace_gets_no_name(team, video):
    """The security reviewer, 4 November: the name of a person is written only for the members of the workspace, so a
    mention made on purpose does not tell the colleagues who is behind an id from elsewhere."""
    outsider = (
        f'<p>Ciao <mention-component id="m1" entity_identifier="{team.estraneo.id}" entity_name="user_mention">'
        "</mention-component> tu</p>"
    )
    assert comment_words(outsider, video.project.workspace_id) == "Ciao tu"
    assert comment_words(outsider, team.other.id) == f"Ciao @{person_name(team.estraneo)} tu"


@pytest.mark.unit
def test_the_words_of_a_comment_made_on_purpose_are_read_at_once():
    """Many "<mention-component" without their end (zeta3-progetti#81): read in a moment, not in seconds."""
    started = time.monotonic()
    assert comment_words("<mention-component x " * 20_000, None).startswith("<mention-component x")
    assert time.monotonic() - started < 1


def client_changes_for(person, issue):
    return list(
        Notification.objects.filter(
            receiver=person, entity_identifier=issue.id, data__issue_activity__field="atlante_client_changes"
        ).values_list("message", flat=True)
    )


@pytest.mark.contract
@pytest.mark.django_db
def test_who_records_the_changes_of_the_client_gets_no_notice_of_them(team, video):
    """Rick, 11 November (riprova breve, segnalazione 3): Alessandra recorded "Chiedi modifiche" on DLVV-6 and got
    "Delta Vini ha chiesto modifiche su ..." herself. Who does something gets no notice of it, here as everywhere:
    the others who correct still get theirs."""
    from plane.atlante.tests.test_approvazioni import answer, to_client

    virginia = logged_in(video.virginia)
    issue, _ = create(virginia, video, name="Reel che correggo io")
    issue = move(virginia, video, issue, "montaggio")
    issue = to_client(virginia, video, issue, "approvazione_cliente")
    # The editor, who will correct, records the answer of the client herself.
    issue, _ = answer(virginia, video, issue, esito="modifiche", nota="Musica più bassa.")
    assert client_changes_for(video.virginia, issue) == []

    # Recorded by someone else: the editor is told.
    issue = to_client(virginia, video, issue, "approvazione_cliente")
    issue, _ = answer(logged_in(video.davide), video, issue, esito="modifiche", nota="Voce più chiara.")
    assert len(client_changes_for(video.virginia, issue)) == 1
    assert client_changes_for(video.davide, issue) == []
