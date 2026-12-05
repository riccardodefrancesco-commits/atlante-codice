# Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""The page Notifiche (compito 03, pezzo 5): the list with the sentences in Italian, and "Segna tutte come lette".
Read, archive and put off one notice stay on Plane's addresses."""

from uuid import UUID

from rest_framework import status
from rest_framework.response import Response

from plane.app.permissions import ROLE, allow_permission
from plane.app.views.base import BaseAPIView
from plane.atlante.notices import KINDS
from plane.atlante.notifications_page import mark_all_read, notifications_payload, unread_counts
from plane.atlante.phases import today
from plane.db.models import Workspace

TABS = ("tutte", "menzioni")
STATES = ("", "non_lette", "rimandate", "archiviate")


def _is_id(value):
    try:
        UUID(str(value))
    except ValueError:
        return False
    return True


def _list(request, name):
    return [value for value in request.query_params.get(name, "").split(",") if value]


class NotificheEndpoint(BaseAPIView):
    """GET ?scheda=tutte|menzioni&stato=non_lette|rimandate|archiviate&clienti=<id,...>&tipi=<tipo,...>."""

    @allow_permission([ROLE.ADMIN, ROLE.MEMBER, ROLE.GUEST], level="WORKSPACE")
    def get(self, request, slug):
        tab = request.query_params.get("scheda", "tutte")
        state = request.query_params.get("stato", "")
        kinds = _list(request, "tipi")
        if tab not in TABS or state not in STATES or any(kind not in KINDS for kind in kinds):
            return Response({"error": "Scheda, stato o tipo sconosciuto."}, status=status.HTTP_400_BAD_REQUEST)
        workspace = Workspace.objects.get(slug=slug)
        payload = notifications_payload(
            workspace, request.user, today(), tab=tab, state=state, clients=_list(request, "clienti"), kinds=kinds
        )
        return Response(payload, status=status.HTTP_200_OK)


class NotificheContoEndpoint(BaseAPIView):
    """GET: the number on the entry Notifiche of the menu, the same as the tab "Tutte" (the unread rows)."""

    @allow_permission([ROLE.ADMIN, ROLE.MEMBER, ROLE.GUEST], level="WORKSPACE")
    def get(self, request, slug):
        workspace = Workspace.objects.get(slug=slug)
        return Response(unread_counts(workspace, request.user), status=status.HTTP_200_OK)


class NotificheLetteEndpoint(BaseAPIView):
    """POST {scheda}: "Segna tutte come lette"; with {ids}, only those (the notices of one row, Rick's test of the
    pezzo 5: opening a row reads all of it)."""

    @allow_permission([ROLE.ADMIN, ROLE.MEMBER, ROLE.GUEST], level="WORKSPACE")
    def post(self, request, slug):
        tab = request.data.get("scheda", "tutte")
        ids = request.data.get("ids")
        if tab not in TABS:
            return Response({"error": "Scheda sconosciuta."}, status=status.HTTP_400_BAD_REQUEST)
        if ids is not None and not (isinstance(ids, list) and all(_is_id(value) for value in ids)):
            return Response({"error": "Notifiche sconosciute."}, status=status.HTTP_400_BAD_REQUEST)
        workspace = Workspace.objects.get(slug=slug)
        return Response({"lette": mark_all_read(workspace, request.user, tab, ids)}, status=status.HTTP_200_OK)
