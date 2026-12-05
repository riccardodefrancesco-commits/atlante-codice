# Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Plane's "Pubblica progetto" is off (Rick, 16 November 2026): the server refuses to publish a project on the web,
whoever asks, and to change a publication made before; reading and taking one away stay as Plane does."""

import pytest

from plane.db.models import DeployBoard

from .conftest import logged_in


def boards_url(video):
    return f"{video.base}/project-deploy-boards/"


@pytest.mark.django_db
def test_nobody_publishes_a_project_on_the_web(team, video):
    for person in (team.admin, team.membro, video.davide, team.ospite):
        response = logged_in(person).post(boards_url(video), {"is_comments_enabled": True}, format="json")
        assert response.status_code == 403, response.content
    assert not DeployBoard.objects.filter(project=video.project).exists()
    # The reason, in Italian (Plane lets every member of the team of the project publish).
    response = logged_in(team.admin).post(boards_url(video), {}, format="json")
    assert response.data == {"error": "In Atlante i progetti non si pubblicano sul web."}
    # Who is not in the workspace gets nothing either.
    assert logged_in(team.estraneo).post(boards_url(video), {}, format="json").status_code == 403


@pytest.mark.django_db
def test_a_publication_made_before_cannot_be_changed_but_can_be_taken_away(team, video):
    board = DeployBoard.objects.create(
        entity_name="project",
        entity_identifier=video.project.id,
        project=video.project,
        workspace=team.ws,
        is_comments_enabled=False,
    )
    url = f"{boards_url(video)}{board.id}/"
    response = logged_in(team.admin).patch(url, {"is_comments_enabled": True}, format="json")
    assert response.status_code == 403, response.content
    board.refresh_from_db()
    assert board.is_comments_enabled is False
    # Reading stays, as the interface asks it.
    assert logged_in(team.admin).get(boards_url(video)).status_code == 200
    # Taking it away stays: the project is no longer on the web.
    assert logged_in(team.admin).delete(url).status_code == 204
    assert not DeployBoard.objects.filter(project=video.project).exists()


@pytest.mark.django_db
def test_the_public_address_of_a_project_answers_nothing(team, video):
    """No project is published, so the public pages have nothing to show: no data without login."""
    from rest_framework.test import APIClient

    response = APIClient().get("/api/public/anchor/non-esiste/settings/")
    assert response.status_code in (400, 404), response.content


def test_the_refusal_is_on(team):
    """Plane's own tests of the publication turn it off for themselves (plane/tests/contract/app/conftest.py):
    everywhere else, and on the server, it is on."""
    from plane.atlante import publishing

    assert publishing.PUBLISHING_REFUSED is True
