# Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""The file storage seen from the browser and from the background work (error ATL-EFZ8 on the Mac).

On the Mac the browser reaches the storage at localhost:9000, while inside Docker that address is the
container itself: the background work uses AWS_S3_INTERNAL_ENDPOINT_URL (plane-minio:9000), the links
for the browser keep AWS_S3_ENDPOINT_URL.
"""

import io
from unittest.mock import MagicMock, patch

import pytest

from plane.bgtasks.export_task import upload_to_s3
from plane.settings.storage import S3Storage


class _Request:
    scheme = "http"

    def get_host(self):
        return "localhost:8000"


@pytest.fixture
def mac_storage(monkeypatch):
    monkeypatch.setenv("USE_MINIO", "0")
    monkeypatch.setenv("AWS_S3_ENDPOINT_URL", "http://localhost:9000")
    monkeypatch.setenv("AWS_REGION", "us-east-1")
    return monkeypatch


@pytest.mark.unit
def test_background_work_uses_the_internal_address(mac_storage):
    mac_storage.setenv("AWS_S3_INTERNAL_ENDPOINT_URL", "http://plane-minio:9000")
    assert S3Storage().s3_client.meta.endpoint_url == "http://plane-minio:9000"


@pytest.mark.unit
def test_links_for_the_browser_keep_the_public_address(mac_storage):
    mac_storage.setenv("AWS_S3_INTERNAL_ENDPOINT_URL", "http://plane-minio:9000")
    assert S3Storage(request=_Request()).s3_client.meta.endpoint_url == "http://localhost:9000"


@pytest.mark.unit
def test_without_the_internal_address_nothing_changes(mac_storage):
    mac_storage.delenv("AWS_S3_INTERNAL_ENDPOINT_URL", raising=False)
    assert S3Storage().s3_client.meta.endpoint_url == "http://localhost:9000"


# The export of a project (error ATL-ADUH on the Mac, 23 November 2026): the zip is uploaded by the background work,
# which has its own client of the storage and so did not use the internal address: "Could not connect" and "Failed".


def _clients_by_address(boto3):
    clients = {}

    def client(*args, **kwargs):
        made = MagicMock()
        made.generate_presigned_url.return_value = "http://localhost:9000/uploads/export.zip"
        clients[kwargs.get("endpoint_url")] = made
        return made

    boto3.client.side_effect = client
    return clients


@pytest.mark.unit
def test_the_export_is_uploaded_through_the_internal_address(settings, mac_storage):
    settings.USE_MINIO = False
    settings.AWS_S3_ENDPOINT_URL = "http://localhost:9000"
    mac_storage.setenv("AWS_S3_INTERNAL_ENDPOINT_URL", "http://plane-minio:9000")
    with patch("plane.bgtasks.export_task.boto3") as boto3, patch("plane.bgtasks.export_task.ExporterHistory"):
        clients = _clients_by_address(boto3)
        upload_to_s3(io.BytesIO(b"zip"), "workspace", "token", "slug")
    assert clients["http://plane-minio:9000"].upload_fileobj.called
    assert not clients["http://localhost:9000"].upload_fileobj.called
    # the link is for the browser: signed on the address the browser reaches
    assert clients["http://localhost:9000"].generate_presigned_url.called


@pytest.mark.unit
def test_the_export_without_the_internal_address_is_as_in_plane(settings, mac_storage):
    settings.USE_MINIO = False
    settings.AWS_S3_ENDPOINT_URL = "http://localhost:9000"
    mac_storage.delenv("AWS_S3_INTERNAL_ENDPOINT_URL", raising=False)
    with patch("plane.bgtasks.export_task.boto3") as boto3, patch("plane.bgtasks.export_task.ExporterHistory"):
        clients = _clients_by_address(boto3)
        upload_to_s3(io.BytesIO(b"zip"), "workspace", "token", "slug")
    assert list(clients) == ["http://localhost:9000"]
    assert clients["http://localhost:9000"].upload_fileobj.called
