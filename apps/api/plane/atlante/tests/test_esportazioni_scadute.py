# Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""La pulizia delle esportazioni scadute (dopo 8 giorni) sul Mac: l'archivio dei file è MinIO, ma con USE_MINIO=0
il lavoro in sottofondo lo cercava su Amazon e i file non si cancellavano mai (trovato correggendo l'esportazione
il 24 novembre, stato.md). Ora usa l'indirizzo interno dell'archivio, come l'esportazione."""

from datetime import timedelta
from unittest import mock

import pytest
from django.test import override_settings
from django.utils import timezone

from plane.bgtasks.exporter_expired_task import delete_old_s3_link
from plane.db.models import ExporterHistory


@pytest.mark.django_db
@override_settings(USE_MINIO=False, AWS_STORAGE_BUCKET_NAME="uploads")
def test_the_expired_exports_are_deleted_from_the_storage_of_the_mac(team, monkeypatch):
    monkeypatch.setenv("AWS_S3_INTERNAL_ENDPOINT_URL", "http://plane-minio:9000")
    old = ExporterHistory.objects.create(
        workspace=team.ws,
        initiated_by=team.admin,
        provider="csv",
        key="export-vecchio.zip",
        url="http://localhost:9000/uploads/export-vecchio.zip",
    )
    ExporterHistory.objects.filter(pk=old.pk).update(created_at=timezone.now() - timedelta(days=9))
    new = ExporterHistory.objects.create(
        workspace=team.ws,
        initiated_by=team.admin,
        provider="csv",
        key="export-nuovo.zip",
        url="http://localhost:9000/uploads/export-nuovo.zip",
    )
    with mock.patch("plane.bgtasks.exporter_expired_task.boto3.client") as client:
        delete_old_s3_link()
    assert client.call_args.kwargs["endpoint_url"] == "http://plane-minio:9000"
    client.return_value.delete_object.assert_called_once_with(Bucket="uploads", Key="export-vecchio.zip")
    old.refresh_from_db()
    new.refresh_from_db()
    assert old.url is None and new.url is not None


@pytest.mark.django_db
@override_settings(USE_MINIO=False)
def test_without_the_internal_address_it_is_as_plane(team, monkeypatch):
    monkeypatch.delenv("AWS_S3_INTERNAL_ENDPOINT_URL", raising=False)
    with mock.patch("plane.bgtasks.exporter_expired_task.boto3.client") as client:
        delete_old_s3_link()
    assert client.call_args.kwargs["endpoint_url"] is None
