# Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""The notices of a task that has been deleted (prova del pezzo 9, segnalazione 1; Rick, 16 November 2026): they
leave the Notifiche of everybody, the numbers and the panel "Ti chiedono" of the Home. Every kind of notice, not only
"Scegli editor e urgenza". The notices stay in the database, as everything Atlante takes away."""

import pytest
from django.utils import timezone

from plane.atlante.home import asks_panel
from plane.atlante.notifications_page import notifications_payload, unread_counts
from plane.atlante.phases import today
from plane.db.models import Issue, Notification

from .conftest import create, logged_in, move


def rows_of(person, workspace, issue):
    page = notifications_payload(workspace, person, today())
    return [row for row in page["rows"] if row["issue"]["id"] == str(issue.id)]


@pytest.mark.unit
@pytest.mark.django_db
def test_the_notices_of_a_deleted_task_leave_the_notifiche_of_everybody(team, video):
    davide = logged_in(video.davide)
    reel, _ = create(davide, video, name="Reel da togliere")
    move(davide, video, reel, "da_girare")
    move(davide, video, reel, "girato")
    other, _ = create(davide, video, name="Reel che resta")
    move(davide, video, other, "da_girare")
    Notification.objects.filter(entity_identifier=reel.id).update(read_at=None)
    told = set(Notification.objects.filter(entity_identifier=reel.id).values_list("receiver_id", flat=True))
    # Daniele (Scegli editor e urgenza, Girato) and Virginia (Tocca a te, Da girare) were told.
    assert {video.daniele.id, video.virginia.id} <= told
    assert rows_of(video.daniele, team.ws, reel) and rows_of(video.virginia, team.ws, reel)
    # Both in "Ti chiedono" too, "Scegli editor e urgenza" included (riprova del giro 2, segnalazione 1).
    for person in (video.daniele, video.virginia):
        assert any(row["issue_id"] == str(reel.id) for row in asks_panel(team.ws, person, today())["rows"])
    before = unread_counts(team.ws, video.virginia)["tutte"]

    # Plane's Elimina of the task.
    response = davide.delete(f"{video.base}/issues/{reel.id}/")
    assert response.status_code == 204, response.content
    assert not Issue.objects.filter(pk=reel.pk).exists()

    for person in (video.daniele, video.virginia):
        assert rows_of(person, team.ws, reel) == []
        assert all(row["issue_id"] != str(reel.id) for row in asks_panel(team.ws, person, today())["rows"])
    # The numbers count only the notices left: the other task's.
    assert unread_counts(team.ws, video.virginia)["tutte"] == before - 1
    assert rows_of(video.virginia, team.ws, other)
    # Also among the put off and the archived ones.
    later = timezone.now() + timezone.timedelta(days=1)
    Notification.objects.filter(entity_identifier=reel.id, receiver=video.virginia).update(snoozed_till=later)
    page = notifications_payload(team.ws, video.virginia, today(), state="rimandate")
    assert all(row["issue"]["id"] != str(reel.id) for row in page["rows"])
    Notification.objects.filter(entity_identifier=reel.id, receiver=video.virginia).update(
        snoozed_till=None, archived_at=timezone.now()
    )
    page = notifications_payload(team.ws, video.virginia, today(), state="archiviate")
    assert all(row["issue"]["id"] != str(reel.id) for row in page["rows"])
    # Nothing is lost: the notices are still in the database.
    assert set(Notification.objects.filter(entity_identifier=reel.id).values_list("receiver_id", flat=True)) == told


@pytest.mark.contract
@pytest.mark.django_db
def test_plane_s_list_and_counter_of_the_notices_skip_a_deleted_task(team, video):
    """Security reviewer, giro 2: Plane's own list of the notices and the red dot of the bar at the top (Plane's
    counter) follow the same rule: nothing of a task that has been deleted, the name of the task included."""
    davide = logged_in(video.davide)
    reel, _ = create(davide, video, name="Reel da togliere")
    move(davide, video, reel, "da_girare")
    virginia = logged_in(video.virginia)
    notices = "/api/workspaces/spazio-prova/users/notifications/"
    counter = "/api/workspaces/spazio-prova/users/notifications/unread/"
    listed = virginia.get(notices)
    assert listed.status_code == 200, listed.content
    assert "Reel da togliere" in str(listed.json())
    before = virginia.get(counter).json()["total_unread_notifications_count"]
    assert before >= 1

    assert davide.delete(f"{video.base}/issues/{reel.id}/").status_code == 204
    assert "Reel da togliere" not in str(virginia.get(notices).json())
    assert virginia.get(counter).json()["total_unread_notifications_count"] == before - 1
