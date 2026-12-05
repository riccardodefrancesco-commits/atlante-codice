# Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""The Home by role and Il tuo lavoro (compito 03, pezzo 2) and the calendars (pezzo 3), for the interface under
/api/atlante/."""

from rest_framework import status
from rest_framework.response import Response

from plane.app.permissions import ROLE, allow_permission
from plane.app.views.base import BaseAPIView
from plane.atlante.calendar import WHICH, date_range, project_calendar, sfera_calendar, your_work_calendar
from plane.atlante.home import assign_menu, home_payload
from plane.atlante.sfera import can_see
from plane.atlante.my_work import visible_tasks
from plane.atlante.workspace_admins import admins_in_every_project
from plane.atlante.your_work import your_work_payload
from plane.db.models import Issue, Project, WorkspaceMember, Workspace
from plane.utils.filters import ComplexFilterBackend, IssueFilterSet

TASK_NOT_FOUND = {"error": "Task non trovata."}
PERSON_NOT_FOUND = {"error": "Persona non trovata."}
BAD_RANGE = {"error": "Giorni del calendario: da e a nel formato AAAA-MM-GG, al massimo due mesi."}
BAD_WHICH = {"error": "Date di: consegna o pubblicazione."}


class PlaneFilters:
    """The "Filtri" of Plane (client, project, phase, urgency...): ?filters= as Plane's lists send it, read by
    Plane's own filter. None when the person chose none."""

    filter_backends = (ComplexFilterBackend,)
    filterset_class = IssueFilterSet

    def chosen_ids(self, request, workspace, **where):
        if not request.query_params.get("filters"):
            return None
        tasks = self.filter_queryset(Issue.issue_objects.filter(workspace=workspace, **where))
        return {str(task_id) for task_id in tasks.values_list("id", flat=True)}


def calendar_query(request):
    """(first day, last day, which date) of ?da=&a=&date=, or the answer for a wrong request."""
    which = request.query_params.get("date", "consegna")
    if which not in WHICH:
        return None, Response(BAD_WHICH, status=status.HTTP_400_BAD_REQUEST)
    try:
        first, last = date_range(request.query_params.get("da", ""), request.query_params.get("a", ""))
    except ValueError:
        return None, Response(BAD_RANGE, status=status.HTTP_400_BAD_REQUEST)
    return (first, last, which), None


class HomeEndpoint(BaseAPIView):
    """GET: the Home of the person who asks, for their role."""

    @allow_permission([ROLE.ADMIN, ROLE.MEMBER, ROLE.GUEST], level="WORKSPACE")
    def get(self, request, slug):
        workspace = Workspace.objects.get(slug=slug)
        return Response(home_payload(workspace, request.user), status=status.HTTP_200_OK)


class AssignMenuEndpoint(BaseAPIView):
    """GET: who can take a task to assign, the freest first, and its delivery if assigned today."""

    @allow_permission([ROLE.ADMIN, ROLE.MEMBER], level="WORKSPACE")
    def get(self, request, slug, issue_id):
        workspace = Workspace.objects.get(slug=slug)
        issue = visible_tasks(workspace, request.user).filter(pk=issue_id).first()
        menu = assign_menu(issue, request.user, None) if issue else None
        if menu is None:
            return Response(TASK_NOT_FOUND, status=status.HTTP_404_NOT_FOUND)
        return Response(menu, status=status.HTTP_200_OK)


class YourWorkEndpoint(PlaneFilters, BaseAPIView):
    """GET: Il tuo lavoro of a person of the workspace, with what the one who asks can see."""

    @allow_permission([ROLE.ADMIN, ROLE.MEMBER, ROLE.GUEST], level="WORKSPACE")
    def get(self, request, slug, user_id):
        workspace = Workspace.objects.get(slug=slug)
        member = WorkspaceMember.objects.filter(workspace=workspace, member_id=user_id, is_active=True).first()
        if member is None:
            return Response(PERSON_NOT_FOUND, status=status.HTTP_404_NOT_FOUND)
        only = self.chosen_ids(request, workspace)
        return Response(your_work_payload(workspace, request.user, member.member, only=only), status=status.HTTP_200_OK)


class YourWorkCalendarEndpoint(PlaneFilters, BaseAPIView):
    """GET ?da=&a=&date=consegna|pubblicazione: the days of Il tuo lavoro of a person, view Calendar (screen 3)."""

    @allow_permission([ROLE.ADMIN, ROLE.MEMBER, ROLE.GUEST], level="WORKSPACE")
    def get(self, request, slug, user_id):
        workspace = Workspace.objects.get(slug=slug)
        member = WorkspaceMember.objects.filter(workspace=workspace, member_id=user_id, is_active=True).first()
        if member is None:
            return Response(PERSON_NOT_FOUND, status=status.HTTP_404_NOT_FOUND)
        query, wrong = calendar_query(request)
        if wrong:
            return wrong
        only = self.chosen_ids(request, workspace)
        payload = your_work_calendar(workspace, request.user, member.member, *query, only=only)
        return Response(payload, status=status.HTTP_200_OK)


class ProjectCalendarEndpoint(PlaneFilters, BaseAPIView):
    """GET ?da=&a=&date=consegna|pubblicazione: the days of the calendar of a project (screen 6)."""

    @allow_permission([ROLE.ADMIN, ROLE.MEMBER, ROLE.GUEST], level="PROJECT")
    def get(self, request, slug, project_id):
        workspace = Workspace.objects.get(slug=slug)
        if not Project.objects.filter(workspace=workspace, pk=project_id).exists():
            return Response({"error": "Progetto non trovato."}, status=status.HTTP_404_NOT_FOUND)
        query, wrong = calendar_query(request)
        if wrong:
            return wrong
        only = self.chosen_ids(request, workspace, project_id=project_id)
        payload = project_calendar(workspace, request.user, project_id, *query, only=only)
        return Response(payload, status=status.HTTP_200_OK)


class SferaAccessEndpoint(BaseAPIView):
    """GET: whether the person sees the Sfera di cristallo: the entry of the menu (compito 03, pezzo 4)."""

    @allow_permission([ROLE.ADMIN, ROLE.MEMBER, ROLE.GUEST], level="WORKSPACE")
    def get(self, request, slug):
        workspace = Workspace.objects.get(slug=slug)
        # Asked at every visit: an admin is also made a member of the projects they are not in yet, for the ways
        # Plane adds workspace members without signals (workspace_admins.py).
        admins_in_every_project(workspace.id, member_ids=[request.user.id])
        return Response({"vede": can_see(workspace, request.user)}, status=status.HTTP_200_OK)


class SferaCalendarEndpoint(PlaneFilters, BaseAPIView):
    """GET ?da=&a=&date=consegna|pubblicazione: the Calendar of the Sfera di cristallo, the releases of everybody
    (screen 8, pezzo 4). Only for who is admin or project manager."""

    @allow_permission([ROLE.ADMIN, ROLE.MEMBER], level="WORKSPACE")
    def get(self, request, slug):
        workspace = Workspace.objects.get(slug=slug)
        if not can_see(workspace, request.user):
            return Response(
                {"error": "La Sfera di cristallo la vedono l'amministratore e i project manager."},
                status=status.HTTP_403_FORBIDDEN,
            )
        admins_in_every_project(workspace.id, member_ids=[request.user.id])  # every project (workspace_admins.py)
        query, wrong = calendar_query(request)
        if wrong:
            return wrong
        only = self.chosen_ids(request, workspace)
        return Response(sfera_calendar(workspace, request.user, *query, only=only), status=status.HTTP_200_OK)
