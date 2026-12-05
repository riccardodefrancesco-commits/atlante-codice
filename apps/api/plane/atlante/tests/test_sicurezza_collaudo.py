# Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""The security of the test server (zeta3-progetti, docs/regole/sicurezza.md, level 2, points 5 and 12; decision of
4 November 2026): behind the proxy the limit of the sign-ins counts the address the proxy writes, not one a browser
makes up; the link of an export lasts 24 hours and the file is never public. On the server itself:
atlante/server/controlla-accessi.sh."""

import io
from unittest.mock import MagicMock, patch
from uuid import uuid4

import pytest
from django.conf import settings
from django.core.cache import cache
from django.test import Client, override_settings
from django.urls import reverse

from plane.authentication.rate_limit import AuthenticationThrottle
from plane.bgtasks import export_task


@pytest.fixture
def clean_limit():
    cache.delete_pattern("throttle_authentication_*")
    yield
    cache.delete_pattern("throttle_authentication_*")


@pytest.mark.unit
@pytest.mark.django_db
def test_made_up_addresses_do_not_escape_the_limit_of_the_sign_ins(instance, clean_limit):
    """15 wrong sign-ins, each with a different made-up X-Forwarded-For: Caddy writes the true address last,
    NUM_PROXIES=1 makes Django read that one, and from the eleventh they are stopped."""
    browser = Client(HTTP_USER_AGENT="Mozilla/5.0")
    stopped = []
    with (
        override_settings(REST_FRAMEWORK={**settings.REST_FRAMEWORK, "NUM_PROXIES": 1}),
        patch.object(AuthenticationThrottle, "rate", "10/minute"),
    ):
        for n in range(1, 16):
            response = browser.post(
                reverse("sign-in"),
                {"email": f"nessuno-{n}@esempio.it", "password": f"sbagliata-{n}"},
                HTTP_X_FORWARDED_FOR=f"198.51.100.{n}, 203.0.113.7",
            )
            stopped.append("RATE_LIMIT_EXCEEDED" in response.url)
    assert stopped == [False] * 10 + [True] * 5


@pytest.mark.unit
@pytest.mark.parametrize("minio", [True, False])
def test_the_link_of_an_export_lasts_24_hours_and_the_file_is_not_public(minio):
    storage = MagicMock()
    storage.generate_presigned_url.return_value = "https://collaudo.esempio.it/uploads/export.zip?firmato"
    with (
        # With MinIO the link is signed for the address of the site, as on the server.
        override_settings(
            USE_MINIO=minio, AWS_S3_URL_PROTOCOL="https:", AWS_S3_CUSTOM_DOMAIN="collaudo.esempio.it/uploads"
        ),
        patch.object(export_task.boto3, "client", return_value=storage),
        patch.object(export_task.ExporterHistory.objects, "get", return_value=MagicMock()),
    ):
        export_task.upload_to_s3(io.BytesIO(b"zip"), uuid4(), "abcdef123456", "spazio-prova")

    assert storage.generate_presigned_url.call_args.kwargs["ExpiresIn"] == 24 * 60 * 60
    assert "ACL" not in storage.upload_fileobj.call_args.kwargs["ExtraArgs"]
