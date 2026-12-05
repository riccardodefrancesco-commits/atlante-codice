# Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""The endpoints of piece 6 (compito 03): the list of projects and the logo and symbol of a client. Only for the
interface, with the session of the team: not in the public API."""

from django.http import HttpResponse
from rest_framework import status
from rest_framework.parsers import MultiPartParser
from rest_framework.response import Response

from plane.app.permissions import ROLE, allow_permission
from plane.app.views.base import BaseAPIView
from plane.atlante import client_images
from plane.atlante.models import Client
from plane.atlante.projects_list import project_rows
from plane.db.models import Workspace

NOT_FOUND = {"error": "Cliente non trovato."}
WRONG_KIND = {"error": "Si caricano solo il logo e il simbolo."}


def _client(slug, pk):
    return Client.objects.filter(workspace__slug=slug, pk=pk).select_related("workspace").first()


class ProjectsListEndpoint(BaseAPIView):
    """GET: the projects the person can see, with the numbers of the cards (screen 4). Also for a guest of the
    workspace: only the projects they are in, without the numbers where they see only their own tasks."""

    @allow_permission([ROLE.ADMIN, ROLE.MEMBER, ROLE.GUEST], level="WORKSPACE")
    def get(self, request, slug):
        workspace = Workspace.objects.get(slug=slug)
        return Response({"progetti": project_rows(workspace, request.user)}, status=status.HTTP_200_OK)


class ClientImageEndpoint(BaseAPIView):
    """GET the image, PUT a new one (a file in "file"), DELETE puts it aside ("Togli"): nothing is deleted."""

    parser_classes = (MultiPartParser,)

    @allow_permission([ROLE.ADMIN, ROLE.MEMBER, ROLE.GUEST], level="WORKSPACE")
    def get(self, request, slug, pk, kind):
        client = _client(slug, pk)
        # A guest sees only the images of the clients of their projects; for the others, as if there were none.
        if client and not client_images.can_look(client.workspace, request.user, client):
            client = None
        image = client_images.current(client, kind) if client and kind in client_images.KINDS else None
        if image is None:
            return HttpResponse(status=status.HTTP_404_NOT_FOUND)
        response = HttpResponse(bytes(image.content), content_type=image.content_type)
        for name, value in client_images.HEADERS.items():
            response[name] = value
        # The address carries the version: the same address is always the same image.
        response["Cache-Control"] = "private, max-age=31536000, immutable"
        return response

    @allow_permission([ROLE.ADMIN, ROLE.MEMBER], level="WORKSPACE")
    def put(self, request, slug, pk, kind):
        client = _client(slug, pk)
        if client is None:
            return Response(NOT_FOUND, status=status.HTTP_404_NOT_FOUND)
        if kind not in client_images.KINDS:
            return Response(WRONG_KIND, status=status.HTTP_400_BAD_REQUEST)
        if not client_images.can_set(client.workspace, request.user, client):
            return Response({"error": client_images.NOT_ALLOWED}, status=status.HTTP_403_FORBIDDEN)
        if client_images.too_many(client):
            return Response({"error": client_images.TOO_MANY}, status=status.HTTP_429_TOO_MANY_REQUESTS)
        content, content_type, error = client_images.checked(request.FILES.get("file"))
        if error:
            return Response({"error": error}, status=status.HTTP_400_BAD_REQUEST)
        client_images.save(client, kind, content, content_type)
        return Response({"immagini": client_images.versions([client.id]).get(client.id, {})}, status=status.HTTP_200_OK)

    @allow_permission([ROLE.ADMIN, ROLE.MEMBER], level="WORKSPACE")
    def delete(self, request, slug, pk, kind):
        client = _client(slug, pk)
        if client is None:
            return Response(NOT_FOUND, status=status.HTTP_404_NOT_FOUND)
        if kind not in client_images.KINDS:
            return Response(WRONG_KIND, status=status.HTTP_400_BAD_REQUEST)
        if not client_images.can_set(client.workspace, request.user, client):
            return Response({"error": client_images.NOT_ALLOWED}, status=status.HTTP_403_FORBIDDEN)
        client_images.put_aside(client, kind)
        return Response({"immagini": client_images.versions([client.id]).get(client.id, {})}, status=status.HTTP_200_OK)
