# Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""How an attachment of a task opens with a click (riprova of 16 November 2026, segnalazione C).

Images and PDFs open in a new tab of the browser; every other file is downloaded. Files that can hold code
(SVG, HTML and anything else outside the list) are always downloaded. The type is the one saved with the
attachment, and the link pins it as the type of the answer: a file saved as an image is always shown as an
image, whatever it really contains.
"""

from django.conf import settings
from botocore.exceptions import ClientError

from plane.utils.exception_logger import log_exception

OPEN_IN_BROWSER = frozenset({"image/jpeg", "image/jpg", "image/png", "image/gif", "image/webp", "application/pdf"})


def saved_type(asset):
    value = (asset.attributes or {}).get("type")
    return value.split(";")[0].strip().lower() if isinstance(value, str) else ""


def attachment_link(storage, asset):
    """The signed link of an attachment: open in the browser for images and PDFs, download for the rest."""
    name = (asset.attributes or {}).get("name")
    content_type = saved_type(asset)
    if content_type not in OPEN_IN_BROWSER:
        return storage.generate_presigned_url(object_name=asset.asset.name, disposition="attachment", filename=name)
    if content_type in settings.INLINE_SAFE_MIME_TYPES:
        return storage.generate_presigned_url(
            object_name=asset.asset.name, disposition="inline", filename=name, content_type=content_type
        )
    # PDF: Plane's list of the types shown in the browser has only images; the link is made the same way.
    try:
        return storage.s3_client.generate_presigned_url(
            "get_object",
            Params={
                "Bucket": storage.aws_storage_bucket_name,
                "Key": str(asset.asset.name),
                "ResponseContentType": content_type,
                "ResponseContentDisposition": storage._get_content_disposition("inline", name),
            },
            ExpiresIn=storage.signed_url_expiration,
            HttpMethod="GET",
        )
    except ClientError as error:
        log_exception(error)
        return None
