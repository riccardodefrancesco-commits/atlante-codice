# Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Duplica, scelta 11 del pezzo 8: la copia punta agli stessi file della task di partenza, e il vecchio indirizzo
degli allegati di Plane non cancella il file se un'altra task lo usa. Revisore di sicurezza, fine 0.5, punto 11:
la regola non aveva un test, e un allegato nel cestino (di una task che si può ancora ripristinare) non contava."""

from unittest import mock

import pytest
from django.utils import timezone

from plane.atlante.tests.conftest import ADMIN, logged_in, make_issue, make_project
from plane.db.models import FileAsset


def attachment(project, issue, name):
    return FileAsset.objects.create(
        asset=name,
        attributes={"name": "brief.pdf", "size": 10},
        workspace=project.workspace,
        project=project,
        issue=issue,
        entity_type="ISSUE_ATTACHMENT",
        is_uploaded=True,
    )


def delete(team, project, issue, asset):
    with mock.patch("django.db.models.fields.files.FieldFile.delete") as removed, mock.patch(
        "plane.app.views.issue.attachment.issue_activity"
    ):
        answer = logged_in(team.admin).delete(
            f"/api/workspaces/spazio-prova/projects/{project.id}/issues/{issue.id}/issue-attachments/{asset.id}/"
        )
    assert answer.status_code == 204, answer.content
    return removed.called


@pytest.mark.django_db
def test_the_file_stays_while_a_task_in_the_bin_still_uses_it(team):
    project, states = make_project(team.ws, "FIL", [(team.admin, ADMIN)])
    a = make_issue(project, states["backlog"], name="Task di partenza")
    b = make_issue(project, states["backlog"], name="La sua copia")
    name = f"{team.ws.id}/brief-condiviso.pdf"
    of_a = attachment(project, a, name)
    of_b = attachment(project, b, name)
    # La copia B viene eliminata: la sua riga del file va nel cestino, ma B si può ripristinare.
    FileAsset.objects.filter(pk=of_b.pk).update(deleted_at=timezone.now())
    assert not delete(team, project, a, of_a)


@pytest.mark.django_db
def test_the_file_goes_with_the_last_attachment(team):
    project, states = make_project(team.ws, "FIL", [(team.admin, ADMIN)])
    a = make_issue(project, states["backlog"], name="Task sola")
    only = attachment(project, a, f"{team.ws.id}/brief-solo.pdf")
    assert delete(team, project, a, only)


# Revisore di sicurezza del controllo del lunedì 23 novembre, punto basso: un file legato a una copia dopo, con il
# collegamento in blocco di Plane, non segnava la copia come usata.


def bulk_bind(user, project, issue, asset):
    from plane.atlante.tests.conftest import logged_in as as_user

    return as_user(user).post(
        f"/api/assets/v2/workspaces/spazio-prova/projects/{project.id}/{issue.id}/bulk/",
        {"asset_ids": [str(asset.id)]},
        format="json",
    )


def description_image(project, user):
    asset = FileAsset.objects.create(
        asset=f"{project.workspace_id}/immagine-{user.id}.png",
        attributes={"name": "immagine.png", "size": 10},
        workspace=project.workspace,
        entity_type="ISSUE_DESCRIPTION",
        is_uploaded=True,
    )
    # The model writes the current user as author: here the person who uploaded it.
    FileAsset.objects.filter(pk=asset.pk).update(created_by=user)
    return asset


@pytest.mark.django_db
def test_a_file_of_somebody_else_bound_to_a_copy_marks_it_as_used(team, video):
    from plane.atlante.models import TaskCopy
    from plane.atlante.tests.test_duplicare_05 import copy_of, duplicate_url

    reel = make_issue(video.project, video.states["montaggio"], name="Reel di partenza")
    copy = copy_of(logged_in(team.membro).post(duplicate_url(video, reel), {}, format="json"))
    # Who made the copy adds an image of theirs: still theirs to take away.
    assert bulk_bind(team.membro, video.project, copy, description_image(video.project, team.membro)).status_code in (
        200,
        204,
    )
    assert TaskCopy.objects.get(issue=copy).used_at is None
    # Somebody else adds one: it is their work, "Annulla la copia" goes.
    assert bulk_bind(team.admin, video.project, copy, description_image(video.project, team.admin)).status_code in (
        200,
        204,
    )
    assert TaskCopy.objects.get(issue=copy).used_at is not None
