# Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""atlante_controllo_server, read by atlante/server/controlla-server.sh (zeta3-progetti, docs/collaudo-0.5.md,
section 1, point 9): a real CSV export of "Zeta3 Collaudo", made by Plane's own job, and removed after the
download. Here the job runs at once instead of in the worker, and the storage is a stand-in."""

import io
import zipfile
from io import StringIO
from unittest import mock

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import override_settings

from plane.bgtasks.export_task import issue_export_task
from plane.db.models import ExporterHistory

LINK = "https://collaudo.esempio.it/uploads/export.zip?X-Amz-Signature=firma"


def answer(**options):
    out = StringIO()
    call_command("atlante_controllo_server", stdout=out, **options)
    return out.getvalue().strip()


@pytest.fixture
def storage():
    """The storage of the server: what is uploaded stays here; the signed link is LINK."""
    with mock.patch("plane.bgtasks.export_task.boto3.client") as client, mock.patch(
        "plane.atlante.management.commands.atlante_controllo_server.S3Storage"
    ) as files:
        client.return_value.generate_presigned_url.return_value = LINK
        yield client.return_value, files.return_value


def worker_does_it_now(**job):
    issue_export_task(**job)


@pytest.mark.django_db
@override_settings(USE_MINIO=True, AWS_S3_URL_PROTOCOL="https:", AWS_S3_CUSTOM_DOMAIN="collaudo.esempio.it/uploads")
def test_a_real_export_of_the_collaudo_then_removed(instance, people_file, storage):
    call_command("atlante_dati_collaudo", persone=people_file, stdout=StringIO())
    uploads, files = storage
    with mock.patch.object(issue_export_task, "delay", side_effect=worker_does_it_now):
        words = answer(esportazione=True).split()

    assert words[0] == "esportazione" and words[2] == LINK
    row = ExporterHistory.objects.get(token=words[1])
    assert (row.status, row.provider, row.initiated_by.email) == ("completed", "csv", "rick@lavoro.esempio.it")
    archive = zipfile.ZipFile(io.BytesIO(uploads.upload_fileobj.call_args.args[0].getvalue()))
    [name] = archive.namelist()
    assert name.endswith(".csv")
    content = archive.read(name).decode("utf-8")
    assert "Reel offerta del mese" in content and "Carosello ricette d'autunno" in content

    assert answer(togli_esportazione=words[1]) == "tolta"
    files.delete_files.assert_called_once_with([row.key])
    assert not ExporterHistory.all_objects.filter(token=words[1]).exists()


@pytest.mark.django_db
def test_without_the_worker_it_says_so_and_leaves_nothing(instance, people_file, storage):
    call_command("atlante_dati_collaudo", persone=people_file, stdout=StringIO())
    with mock.patch.object(issue_export_task, "delay"):
        assert answer(esportazione=True, attesa=0) == "esportazione non-riuscita il-worker-non-risponde"
    assert not ExporterHistory.all_objects.exists()


@pytest.mark.django_db
def test_it_removes_only_its_own_exports(team, storage):
    _, files = storage
    someone = ExporterHistory.objects.create(
        workspace=team.ws, initiated_by=team.admin, provider="csv", key="export-di-rick.zip"
    )
    assert answer(togli_esportazione=someone.token) == "non-trovata"
    assert answer(togli_esportazione="inventato") == "non-trovata"
    files.delete_files.assert_not_called()
    assert ExporterHistory.objects.filter(pk=someone.pk).exists()


@pytest.mark.django_db
def test_without_the_collaudo_or_a_question():
    assert answer(esportazione=True) == "esportazione non-riuscita manca-zeta3-collaudo"
    with pytest.raises(CommandError):
        call_command("atlante_controllo_server", stdout=StringIO())
