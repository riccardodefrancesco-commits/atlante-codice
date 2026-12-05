# Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""A real CSV export on the test server, for atlante/server/controlla-server.sh (zeta3-progetti,
docs/collaudo-0.5.md, section 1, point 9). One line per answer, easy to read from the shell.

    python manage.py atlante_controllo_server --esportazione
        Exports the tasks of "Zeta3 Collaudo" as its first administrator would from Impostazioni, Esporta: the
        same row of the history and the same job, done by the worker. Waits for it, then writes
        "esportazione <token> <signed link>", or "esportazione non-riuscita <why>" (and removes what it made).
    python manage.py atlante_controllo_server --togli-esportazione <token>
        After the download from the internet: removes that export, its file and its row, so that nobody finds
        it among their exports. Only an export made by --esportazione: "tolta" or "non-trovata".

The signed link is written for the script only (it opens the file for 24 hours); the script does not print it.
"""

import time

from django.core.management.base import BaseCommand, CommandError

from plane.bgtasks.export_task import issue_export_task
from plane.db.models import ExporterHistory, Project, Workspace, WorkspaceMember
from plane.settings.storage import S3Storage

from .atlante_dati_collaudo import WORKSPACE_SLUG

# The name of the row in the history of the exports: --togli-esportazione removes only these.
CHECK_NAME = "Controllo del server"
ADMIN = 20


class Command(BaseCommand):
    help = "Esportazione CSV vera sul server di prova (per controlla-server.sh), e poi la toglie."

    def add_arguments(self, parser):
        parser.add_argument("--esportazione", action="store_true", help="Fa un'esportazione CSV vera e la aspetta.")
        parser.add_argument("--togli-esportazione", metavar="TOKEN", help="Toglie l'esportazione fatta dal controllo.")
        parser.add_argument("--attesa", type=int, default=120, help="Secondi di attesa del lavoro (120).")

    def handle(self, *args, **options):
        if options["togli_esportazione"]:
            self.stdout.write("tolta" if remove(options["togli_esportazione"]) else "non-trovata")
        elif options["esportazione"]:
            self.stdout.write(export(options["attesa"]))
        else:
            raise CommandError("Indica cosa fare: --esportazione oppure --togli-esportazione <token>.")


def export(wait):
    """The export of the collaudo's projects as its first administrator, done by the worker."""
    workspace = Workspace.objects.filter(slug=WORKSPACE_SLUG).first()
    if workspace is None:
        return f"esportazione non-riuscita manca-{WORKSPACE_SLUG}"
    admin = (
        WorkspaceMember.objects.filter(workspace=workspace, role=ADMIN, is_active=True, member__is_bot=False)
        .order_by("created_at")
        .first()
    )
    if admin is None:
        return "esportazione non-riuscita nessun-amministratore"
    # As the view of Plane does without a choice: the active projects the person is a member of.
    projects = [
        str(project_id)
        for project_id in Project.objects.filter(
            workspace=workspace,
            project_projectmember__member=admin.member,
            project_projectmember__is_active=True,
            archived_at__isnull=True,
        ).values_list("id", flat=True)
    ]
    row = ExporterHistory.objects.create(
        workspace=workspace,
        project=projects,
        initiated_by=admin.member,
        provider="csv",
        type="issue_exports",
        name=CHECK_NAME,
    )
    issue_export_task.delay(
        provider="csv",
        workspace_id=workspace.id,
        project_ids=projects,
        token_id=row.token,
        multiple=False,
        slug=workspace.slug,
    )
    end = time.monotonic() + wait
    while True:
        row.refresh_from_db(fields=["status", "url"])
        if row.status == "completed" and row.url:
            return f"esportazione {row.token} {row.url}"
        if row.status == "failed" or time.monotonic() > end:
            status = row.status if row.status == "failed" else "il-worker-non-risponde"
            remove(row.token)
            return f"esportazione non-riuscita {status}"
        time.sleep(1)


def remove(token):
    """Removes an export made by this command: the file in the storage and the row."""
    row = ExporterHistory.all_objects.filter(token=token, name=CHECK_NAME).first()
    if row is None:
        return False
    if row.key:
        S3Storage().delete_files([row.key])
    row.delete(soft=False)
    return True
