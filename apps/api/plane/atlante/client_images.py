# Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""The logo and the symbol of a client (compito 03, pezzo 6; docs/proposta-elenco-progetti.md of zeta3-progetti,
"Logo e simbolo del cliente"). The logo, horizontal, goes on the cards of the projects; the symbol, square, on the
small things: the list of projects, the menu of the projects, the filters.

They are small files kept in the database, read only through Atlante by the team of the workspace: no link that
works without the session, no file storage to set up. PNG, JPEG, WebP or SVG, up to 1 MB. An SVG can carry code: it
is refused if it has scripts, events, embedded pages or links to other addresses, and it is always sent with rules
that keep the browser from running anything, also when it is opened by itself.

Nothing is ever deleted: a new image or "Togli" puts the old one aside (removed_at)."""

import re
from datetime import timedelta
from xml.etree import ElementTree

from django.db import transaction
from django.utils import timezone

from plane.atlante.models import Client, ClientImage, ProjectClient, ProjectRole
from plane.atlante.my_work import ADMIN, PROJECT_MANAGER
from plane.db.models import ProjectMember, WorkspaceMember

# The team of the workspace: admins and members (Plane's roles); below, the guests.
TEAM = 15

KINDS = ("logo", "simbolo")
MAX_BYTES = 1024 * 1024
TYPES = {"image/png": b"\x89PNG\r\n\x1a\n", "image/jpeg": b"\xff\xd8\xff", "image/webp": b"RIFF", "image/svg+xml": None}
# Sent with every image: the browser shows it and runs nothing, not even an SVG opened in its own tab.
HEADERS = {
    "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; img-src data:; sandbox",
    "X-Content-Type-Options": "nosniff",
    "Cross-Origin-Resource-Policy": "same-site",
}
TOO_BIG = "L'immagine è troppo grande: al massimo 1 MB."
WRONG_TYPE = "Va bene un'immagine PNG, JPG, WebP o SVG."
UNSAFE_SVG = "Questo SVG contiene codice o collegamenti esterni: salvalo di nuovo come immagine semplice o usa un PNG."
NOT_ALLOWED = "Logo e simbolo li caricano l'amministratore, i project manager e il referente interno del cliente."

SVG = "http://www.w3.org/2000/svg"
XSL = b"/1999/xsl/transform"
XML_DECLARATION = re.compile(rb"^(\xef\xbb\xbf)?\s*<\?xml\s[^?]*\?>", re.IGNORECASE)
CONTROL = re.compile(r"[\x00-\x20]")
URL = re.compile(r"url\(([^)]*)\)")
# At most so many images for a client in an hour: nothing is deleted, so the database does not fill up.
UPLOADS_PER_HOUR = 20
TOO_MANY = "Troppe immagini caricate in poco tempo per questo cliente: riprova tra un'ora."
# Elements that can run code, show other pages or load other files.
FORBIDDEN = {"script", "foreignobject", "iframe", "embed", "object", "audio", "video", "handler", "listener"}
SAFE_LINK = re.compile(r"^(#|data:image/(png|jpeg|webp|gif);base64,)", re.IGNORECASE)


def can_set(workspace, user, client):
    """Admins, the project managers of a project of this client and the client's internal contact ("referente
    interno"), as the other data of the client sheet (28 October). Being project manager of another project is not
    enough (security reviewer, fine 0.5, point 1: a member made themselves project manager of their own project).
    The Account of the client's projects comes with the permissions of release 0.6."""
    if client.internal_contact_id == user.id:
        return True
    if WorkspaceMember.objects.filter(workspace=workspace, member=user, is_active=True, role=ADMIN).exists():
        return True
    return (
        ProjectRole.objects.of_members()
        .filter(
            role=PROJECT_MANAGER,
            member=user,
            project__in=ProjectClient.objects.filter(client=client).values("project_id"),
            project__deleted_at__isnull=True,
            project__archived_at__isnull=True,
        )
        .exists()
    )


def project_managers_follow_the_client(project, actor):
    """The client of a project changed (or a project was duplicated for another client) by somebody who is not a
    workspace admin: a project manager who is not an admin, and not already project manager of a project of the new
    client, does not keep the role there; otherwise changing the client would give them the images of any client (second security review of the
    giro di fine 0.5). An admin puts them back if it is right. Returns the people taken away."""
    from plane.atlante import registro

    client_id = ProjectClient.objects.filter(project=project).values_list("client_id", flat=True).first()
    if client_id is None:
        return []
    admins = WorkspaceMember.objects.filter(workspace_id=project.workspace_id, is_active=True, role=ADMIN).values(
        "member_id"
    )
    # A workspace admin who links the client decides the roles too: nothing changes.
    if admins.filter(member_id=getattr(actor, "id", None)).exists():
        return []
    elsewhere = (
        ProjectRole.objects.of_members()
        .filter(role=PROJECT_MANAGER, project__atlante_client_link__client_id=client_id)
        .exclude(project=project)
        .values("member_id")
    )
    gone = ProjectRole.objects.filter(project=project, role=PROJECT_MANAGER).exclude(member_id__in=admins)
    gone = gone.exclude(member_id__in=elsewhere).select_related("member")
    names = [row.member.first_name or row.member.display_name for row in gone]
    if names:
        gone.delete()
        registro.write(project.workspace, actor, "ruoli_tolti", f"Project manager: {', '.join(names)}", project)
    return names


def can_look(workspace, user, client):
    """The team sees the images of every client; a guest only the ones of the clients of the projects they are in,
    for the squares of the menu and the cards of their projects (prova del pezzo 6)."""
    if WorkspaceMember.objects.filter(workspace=workspace, member=user, is_active=True, role__gte=TEAM).exists():
        return True
    # Everything inside the workspace, also if one day this is called without Plane's check of the workspace
    # (security reviewer, prova del pezzo 6).
    if client.workspace_id != workspace.id:
        return False
    if not WorkspaceMember.objects.filter(workspace=workspace, member=user, is_active=True).exists():
        return False
    return ProjectMember.objects.filter(
        workspace=workspace,
        member=user,
        is_active=True,
        project__deleted_at__isnull=True,
        project_id__in=ProjectClient.objects.filter(client=client, workspace=workspace).values("project_id"),
    ).exists()


def _local(tag):
    return tag.rsplit("}", 1)[-1].lower() if isinstance(tag, str) else ""


def _namespace(tag):
    return tag[1:].split("}", 1)[0] if isinstance(tag, str) and tag.startswith("{") else ""


def _squeezed(value):
    """Without spaces, tabs and new lines: "java&#9;script:" is still "javascript:"."""
    return CONTROL.sub("", value or "").lower()


def _only_local_urls(text):
    """ "url(#gradient)" is a part of the drawing; any other url() loads something else."""
    return all(found.strip("'\"").startswith("#") for found in URL.findall(_squeezed(text)))


def svg_is_safe(content):
    """Only a drawing, after the security reviewer of piece 6: no DOCTYPE or entities (they can read files or grow
    without end), no processing instructions or XSLT (they can build a script), only elements of SVG, no scripts,
    events or animations that change a link, no links or url() outside the file, also hidden with tabs or new
    lines."""
    lowered = content.lower()
    if b"<!doctype" in lowered or b"<!entity" in lowered:
        return False
    if b"<?" in XML_DECLARATION.sub(b"", content, count=1) or XSL in lowered:
        return False
    try:
        root = ElementTree.fromstring(content)
    except ElementTree.ParseError:
        return False
    if _local(root.tag) != "svg":
        return False
    for element in root.iter():
        tag = _local(element.tag)
        if tag in FORBIDDEN or _namespace(element.tag) not in ("", SVG):
            return False
        for name, value in element.attrib.items():
            attribute = _local(name)
            squeezed = _squeezed(value)
            if attribute.startswith("on"):
                return False
            if attribute == "href" and not SAFE_LINK.match(value.strip()):
                return False
            if attribute == "attributename" and squeezed.rsplit(":", 1)[-1] == "href":
                return False
            if "javascript:" in squeezed or "vbscript:" in squeezed or not _only_local_urls(value):
                return False
        if (
            tag == "style"
            and element.text
            and ("@import" in _squeezed(element.text) or not _only_local_urls(element.text))
        ):
            return False
    return True


def checked(upload):
    """(content, content type, None) or (None, None, the reason in Italian)."""
    if upload is None:
        return None, None, WRONG_TYPE
    if upload.size > MAX_BYTES:
        return None, None, TOO_BIG
    content = upload.read(MAX_BYTES + 1)
    if len(content) > MAX_BYTES:
        return None, None, TOO_BIG
    for content_type, magic in TYPES.items():
        if magic and content.startswith(magic):
            if content_type == "image/webp" and content[8:12] != b"WEBP":
                continue
            return content, content_type, None
    if content.lstrip()[:5].lower() in (b"<?xml", b"<svg ") or b"<svg" in content[:1024].lower():
        if not svg_is_safe(content):
            return None, None, UNSAFE_SVG
        return content, "image/svg+xml", None
    return None, None, WRONG_TYPE


def current(client, kind):
    return ClientImage.objects.filter(client=client, kind=kind, removed_at__isnull=True).first()


def _lock(client):
    """One change at a time for a client: two uploads together do not leave two images in use, or none."""
    Client.objects.select_for_update().filter(pk=client.pk).first()


def put_aside(client, kind):
    with transaction.atomic():
        _lock(client)
        ClientImage.objects.filter(client=client, kind=kind, removed_at__isnull=True).update(removed_at=timezone.now())


def too_many(client):
    since = timezone.now() - timedelta(hours=1)
    return ClientImage.objects.filter(client=client, created_at__gte=since).count() >= UPLOADS_PER_HOUR


def save(client, kind, content, content_type):
    with transaction.atomic():
        _lock(client)
        ClientImage.objects.filter(client=client, kind=kind, removed_at__isnull=True).update(removed_at=timezone.now())
        return ClientImage.objects.create(
            client=client, kind=kind, content=content, content_type=content_type, workspace_id=client.workspace_id
        )


def versions(client_ids):
    """{client id: {"logo": version, "simbolo": version}}: the version goes in the address, so a new image is
    read again and the same one stays in the browser."""
    found = {}
    for client_id, kind, image_id in ClientImage.objects.filter(
        client_id__in=client_ids, removed_at__isnull=True
    ).values_list("client_id", "kind", "id"):
        found.setdefault(client_id, {})[kind] = image_id.hex[:12]
    return found
