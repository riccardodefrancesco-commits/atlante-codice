# Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""zeta3-progetti#90: the history of the versions of a Page. At every save Plane's background job
`track_page_version` stopped with "'Page' object has no attribute 'description'", so no version was ever kept (the
text was saved). Fixed with Plane's own proposed fix (makeplane/plane#10159), taken as it is.

Plane's unit tests call the job by itself. This one goes the whole way: a person saves a Page from its address,
the job runs as on the server, and the version is there."""

from unittest import mock

import pytest

from plane.atlante.tests.conftest import logged_in
from plane.bgtasks.page_version_task import track_page_version
from plane.db.models import Page, PageVersion, ProjectPage


def run_now(**kwargs):
    """The job, at once and in the same process: in the tests there is no worker."""
    track_page_version(**kwargs)


@pytest.mark.contract
@pytest.mark.django_db
def test_saving_a_page_keeps_its_version(team, video):
    page = Page.objects.create(workspace=team.ws, owned_by=team.membro, name="Appunti della riunione", access=0)
    ProjectPage.objects.create(workspace=team.ws, project=video.project, page=page, created_by=team.membro)
    member = logged_in(team.membro)
    url = f"{video.base}/pages/{page.id}/description/"
    body = {"type": "doc", "content": [{"type": "paragraph", "content": [{"type": "text", "text": "Prima riga"}]}]}

    with (
        mock.patch("plane.app.views.page.base.track_page_version.delay", side_effect=run_now) as job,
        mock.patch("plane.app.views.page.base.page_transaction.delay"),
        mock.patch("plane.bgtasks.page_version_task.log_exception") as logged,
    ):
        response = member.patch(url, {"description_html": "<p>Prima riga</p>", "description_json": body}, format="json")
        assert response.status_code == 200, response.content
        assert job.called and not logged.called, logged.call_args  # the job ran and stopped on nothing

        (version,) = PageVersion.objects.filter(page=page)
        assert version.description_html == "<p>Prima riga</p>" and version.description_json == body
        assert version.owned_by_id == team.membro.id

        # A second save of the same person a moment later updates that version, as Plane does: no new row.
        response = member.patch(url, {"description_html": "<p>Prima riga, corretta</p>"}, format="json")
        assert response.status_code == 200, response.content
        (version,) = PageVersion.objects.filter(page=page)
        assert version.description_html == "<p>Prima riga, corretta</p>" and not logged.called
