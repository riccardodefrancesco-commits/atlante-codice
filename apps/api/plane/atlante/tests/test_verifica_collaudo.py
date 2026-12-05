# Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Section 3 of the online trial ("Cosa deve succedere") holds on the prepared data, and checking it
leaves no trace: same tasks, same answers of the client, no notice for anybody."""

from datetime import timedelta
from io import StringIO

from unittest import mock

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError

from plane.atlante.models import ClientApproval
from plane.atlante.monthly_reports import create_monthly_reports, report_name
from plane.atlante.phases import as_on, today
from plane.db.models import Issue, IssueActivity, Notification, Project


@pytest.mark.unit
@pytest.mark.django_db
def test_every_row_of_section_3_holds_and_nothing_changes(instance, people_file):
    call_command("atlante_dati_collaudo", persone=people_file)
    before = {
        "tasks": Issue.issue_objects.filter(workspace__slug="zeta3-collaudo").count(),
        "projects": Project.objects.filter(workspace__slug="zeta3-collaudo").count(),
        "answers": list(ClientApproval.objects.order_by("id").values_list("status", flat=True)),
        "history": IssueActivity.objects.count(),
        "notices": Notification.objects.filter(read_at__isnull=True).count(),
    }
    out = StringIO()

    call_command("atlante_verifica_collaudo", stdout=out)

    report = out.getvalue()
    assert "NO " not in report, report
    # docs/collaudo-0.5.md, section 3: the first part 0-9, Alessandra 1-10, Virginia 1-6, Giulia 1-7.
    assert report.count("OK ") == 10 + 10 + 6 + 7, report
    after = {
        "tasks": Issue.issue_objects.filter(workspace__slug="zeta3-collaudo").count(),
        "projects": Project.objects.filter(workspace__slug="zeta3-collaudo").count(),
        "answers": list(ClientApproval.objects.order_by("id").values_list("status", flat=True)),
        "history": IssueActivity.objects.count(),
        "notices": Notification.objects.filter(read_at__isnull=True).count(),
    }
    assert after == before


@pytest.mark.unit
@pytest.mark.django_db
def test_the_reports_the_server_creates_by_itself_do_not_stop_the_check(instance, people_file):
    """docs/collaudo-0.5.md, section 1, point 6: from the first day of the next month the space has the prepared
    report and the one the server created, in Social and in Video. Giulia 5 reads the prepared one."""
    call_command("atlante_dati_collaudo", persone=people_file)
    next_month = (today().replace(day=1) + timedelta(days=32)).replace(day=1)
    with as_on(next_month):
        assert create_monthly_reports(next_month) == 2
    out = StringIO()

    call_command("atlante_verifica_collaudo", stdout=out)

    report = out.getvalue()
    assert "NO " not in report, report
    assert f"{report_name(today().replace(day=1))}: 5 sezioni." in report


@pytest.mark.unit
@pytest.mark.django_db
def test_the_rows_read_what_release_05_shows(instance, people_file):
    """docs/collaudo-0.5.md, section 1, point 7: the rows read the Home of release 0.5 and the notice "Da guardare"
    on the page Notifiche, not any notice. Without the notice to the reviewer, row 5 of the first part says NO."""
    from plane.atlante import reviews

    call_command("atlante_dati_collaudo", persone=people_file)
    original = reviews._notify

    def without_da_guardare(issue, who, field, *args, **kwargs):
        if field != "atlante_to_review":
            return original(issue, who, field, *args, **kwargs)

    out = StringIO()
    with mock.patch.object(reviews, "_notify", side_effect=without_da_guardare), pytest.raises(CommandError):
        call_command("atlante_verifica_collaudo", stdout=out)

    report = out.getvalue()
    assert "NO  Prima parte 5" in report and 'Giulia senza l\'avviso "Da guardare"' in report, report
    assert "OK  Prima parte 3" in report  # the panel "Da assegnare" of the Home of release 0.5


@pytest.mark.unit
@pytest.mark.django_db
def test_the_new_rows_say_no_when_atlante_does_not_do_it(instance, people_file):
    """docs/collaudo-0.5.md, section 1, point 8: the rows marked "nuova" have their check. If a notice put off to
    tomorrow never came back, Giulia 7 says NO."""
    from plane.atlante import notifications_page

    call_command("atlante_dati_collaudo", persone=people_file)
    out = StringIO()
    with mock.patch.object(notifications_page, "wake_up"), pytest.raises(CommandError):
        call_command("atlante_verifica_collaudo", stdout=out)

    report = out.getvalue()
    assert "NO  Giulia 7: le notifiche di oggi" in report and "domani non torna in cima da leggere" in report, report
    for row in ("Prima parte 0", "Prima parte 9", "Alessandra 8", "Alessandra 9", "Alessandra 10", "Virginia 5"):
        assert f"OK  {row}" in report, row


@pytest.mark.unit
def test_one_task_done_in_the_month_is_singular_and_the_check_accepts_it():
    """zeta3-progetti#112: on 2 December a social project had "1 di 14 fatta a dicembre", singular and right
    (riprova del pezzo 6), and the check of row "Alessandra 10" called it a problem: it wanted "fatte"."""
    from plane.atlante.management.commands.atlante_verifica_collaudo import PROGRESS
    from plane.atlante.projects_list import progress_texts

    for done in (0, 1, 9):
        card, _ = progress_texts(done, 14, "dicembre")
        assert PROGRESS.match(card), card
    assert progress_texts(1, 14, "dicembre")[0] == "1 di 14 fatta a dicembre"
    assert not PROGRESS.match("Nessuna task a dicembre")
