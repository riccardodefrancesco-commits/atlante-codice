# Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""With a click, images and PDFs open in a new tab, every other file is downloaded; files that can hold
code (SVG, HTML) are always downloaded (sessione di pulizia della 0.5, punto 5)."""

from types import SimpleNamespace
from urllib.parse import parse_qs, urlparse

import pytest

from plane.atlante.attachments import attachment_link
from plane.settings.storage import S3Storage


@pytest.fixture
def storage(monkeypatch):
    monkeypatch.setenv("USE_MINIO", "0")
    monkeypatch.setenv("AWS_S3_ENDPOINT_URL", "http://localhost:9000")
    monkeypatch.setenv("AWS_REGION", "us-east-1")
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "chiave-di-prova")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "segreto-di-prova")
    monkeypatch.setenv("AWS_S3_BUCKET_NAME", "uploads")
    return S3Storage()


def _answer(storage, name, content_type):
    asset = SimpleNamespace(asset=SimpleNamespace(name=f"spazio/{name}"), attributes={"name": name, "type": content_type})
    query = parse_qs(urlparse(attachment_link(storage, asset)).query)
    return query["response-content-disposition"][0].split(";")[0], query.get("response-content-type", [None])[0]


@pytest.mark.unit
@pytest.mark.parametrize(
    "name, content_type",
    [("foto.png", "image/png"), ("foto.jpg", "image/jpeg"), ("anima.gif", "image/gif"), ("bozza.pdf", "application/pdf")],
)
def test_images_and_pdfs_open_in_the_browser(storage, name, content_type):
    assert _answer(storage, name, content_type) == ("inline", content_type)


@pytest.mark.unit
@pytest.mark.parametrize(
    "name, content_type",
    [
        ("logo.svg", "image/svg+xml"),
        ("pagina.html", "text/html"),
        ("pagina.htm", "text/html; charset=utf-8"),
        ("script.js", "text/javascript"),
        ("archivio.zip", "application/zip"),
        ("testo.docx", "application/vnd.openxmlformats-officedocument.wordprocessingml.document"),
        ("senza-tipo", ""),
    ],
)
def test_every_other_file_is_downloaded(storage, name, content_type):
    assert _answer(storage, name, content_type)[0] == "attachment"
