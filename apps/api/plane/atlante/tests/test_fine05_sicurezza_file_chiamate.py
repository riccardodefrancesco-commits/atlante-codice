# Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Revisore di sicurezza, giro di fine 0.5, parte 2 (chiamate verso l'esterno).

Era un difetto atteso, corretto il 24 novembre: quando un membro aggiungeva un link a una task, il
server di Atlante visitava da solo quell'indirizzo (titolo e icona, plane/bgtasks/work_item_link_task.py
di Plane). Era una chiamata verso l'esterno che non risultava decisa (docs/regole/sicurezza.md, livello 1, punto 9) e che il test della
telemetria (test_nessuna_chiamata_esterna.py) non copre. Dati inventati.
"""

from unittest import mock

import pytest

from plane.atlante.hidden_features import LINK_PREVIEW
from plane.atlante.tests.conftest import MEMBER, logged_in, make_issue, make_project
from plane.bgtasks.work_item_link_task import crawl_work_item_link_title
from plane.db.models import IssueLink


@pytest.mark.unit
@pytest.mark.django_db
def test_un_link_aggiunto_a_una_task_non_fa_chiamate_verso_l_esterno(team):
    """Scelta di Rick del 23 novembre: l'anteprima dei link si spegne con un interruttore spento
    (hidden_features.LINK_PREVIEW), non si cancella. Il link resta con il suo indirizzo."""
    project, states = make_project(team.ws, "LINK", [(team.membro, MEMBER)])
    issue = make_issue(project, states["backlog"])
    with (
        mock.patch("plane.bgtasks.work_item_link_task.safe_get") as visit,
        mock.patch("plane.bgtasks.work_item_link_task.crawl_work_item_link_title.delay") as queued,
        mock.patch("plane.app.views.issue.link.issue_activity"),
    ):
        # Il lavoro in sottofondo, come lo farebbe Celery, ma subito.
        queued.side_effect = lambda link_id, url: crawl_work_item_link_title(link_id, url)
        answer = logged_in(team.membro).post(
            f"/api/workspaces/spazio-prova/projects/{project.id}/issues/{issue.id}/issue-links/",
            {"url": "https://sito-inventato.example/pagina", "title": ""},
            format="json",
        )
    assert answer.status_code == 201
    # Nessuna visita dell'indirizzo da parte del server: niente titolo né icona letti fuori.
    assert not visit.called
    link = IssueLink.objects.get(pk=answer.json()["id"])
    assert link.url == "https://sito-inventato.example/pagina" and link.metadata in (None, {})


@pytest.mark.unit
def test_l_anteprima_dei_link_e_spenta_non_cancellata():
    assert LINK_PREVIEW is False
