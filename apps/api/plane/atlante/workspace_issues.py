# Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""The workspace's "all work items" also as list and board, for the agency board
(columns by phase, rows by client).

In free Plane that view is a table only and its server answers without groups.
This class keeps all of Plane's view (who sees what, filters, annotations) and adds
the groups the same way Plane already does on the "your work" page. Without
group_by it is Plane's own answer, plus the client of each work item.

It answers on Plane's own address (registered before Plane's in plane/urls.py), so
Plane's interface keeps using its own service.
"""

import copy

from django.db.models import F, Q
from django.utils.decorators import method_decorator
from django.views.decorators.gzip import gzip_page
from rest_framework import status
from rest_framework.response import Response

from plane.app.permissions import ROLE, allow_permission
from plane.app.views.view.base import WorkspaceViewIssuesViewSet
from plane.atlante.calendar import closed_by_others, finished_parts
from plane.atlante.my_work import coming_rows, person_rows, start_of
from plane.atlante.phases import today
from plane.atlante.sfera import can_see, followed_projects, moments_of_states, phase_board
from plane.atlante.workspace_admins import admins_in_every_project
from plane.db.models import Workspace, WorkspaceMember
from plane.atlante.grouping import (
    APPROVAL_FIELD,
    CARD_FIELDS,
    CLIENT_FIELD,
    COPY_FIELD,
    PUBLISH_FIELD,
    PEOPLE_FIELDS,
    WORK_TYPE_FIELD,
    annotate_atlante_fields,
)
from plane.utils.grouper import issue_group_values, issue_on_results, issue_queryset_grouper
from plane.utils.issue_filters import issue_filters
from plane.utils.order_queryset import order_issue_queryset
from plane.utils.paginator import GroupedOffsetPaginator, SubGroupedOffsetPaginator

# The same count rule Plane uses for grouped lists (no drafts, no archived, intake only if accepted).
COUNT_FILTER = Q(
    Q(issue_intake__status=1) | Q(issue_intake__status=-1) | Q(issue_intake__status=2) | Q(issue_intake__isnull=True),
    archived_at__isnull=True,
    is_draft=False,
)


def _with_client(on_results):
    """Plane's table rows do not carry Atlante's fields (client, publication date, kind of work, the card's
    label): add them."""

    def results(issues):
        rows = on_results(issues)
        for row, issue in zip(rows, issues):
            client_id = getattr(issue, CLIENT_FIELD, None)
            row[CLIENT_FIELD] = str(client_id) if client_id else None
            publish = getattr(issue, PUBLISH_FIELD, None)
            row[PUBLISH_FIELD] = publish.isoformat() if publish else None
            row[WORK_TYPE_FIELD] = getattr(issue, WORK_TYPE_FIELD, None)
            made_by = getattr(issue, COPY_FIELD, None)
            row[COPY_FIELD] = str(made_by) if made_by else None
            due = getattr(issue, APPROVAL_FIELD, None)
            row[APPROVAL_FIELD] = due.isoformat() if due else None
            for field in CARD_FIELDS:
                value = getattr(issue, field, None)
                row[field] = [str(item) for item in value] if field in PEOPLE_FIELDS and value is not None else value
        return rows

    return results


class AtlanteWorkspaceIssuesViewSet(WorkspaceViewIssuesViewSet):
    def apply_annotations(self, issues):
        return annotate_atlante_fields(super().apply_annotations(issues))

    def paginate(self, *args, **kwargs):
        if kwargs.get("paginator_cls") is None and kwargs.get("on_results") is not None:
            kwargs["on_results"] = _with_client(kwargs["on_results"])
        return super().paginate(*args, **kwargs)

    @method_decorator(gzip_page)
    @allow_permission(allowed_roles=[ROLE.ADMIN, ROLE.MEMBER, ROLE.GUEST], level="WORKSPACE")
    def list(self, request, slug):
        group_by = request.GET.get("group_by", False)
        if not group_by:
            return super().list(request, slug=slug)
        sub_group_by = request.GET.get("sub_group_by", False)
        if group_by == sub_group_by:
            return Response(
                {"error": "Group by and sub group by cannot have same parameters"}, status=status.HTTP_400_BAD_REQUEST
            )

        # The same steps as Plane's own list: filters, who sees what, order.
        issue_queryset = self.filter_queryset(self.get_queryset())
        filters = issue_filters(request.query_params, "GET")
        issue_queryset = issue_queryset.filter(**filters).filter(self._get_project_permission_filters())
        total_issue_queryset = copy.deepcopy(issue_queryset).only("id")
        issue_queryset = self.apply_annotations(issue_queryset)
        issue_queryset, order_by_param = order_issue_queryset(
            issue_queryset=issue_queryset, order_by_param=request.GET.get("order_by", "-created_at")
        )
        issue_queryset = issue_queryset_grouper(queryset=issue_queryset, group_by=group_by, sub_group_by=sub_group_by)

        def group_values(field):
            return issue_group_values(
                field=field, slug=slug, filters=filters, queryset=total_issue_queryset, user=request.user
            )

        common = {
            "request": request,
            "order_by": order_by_param,
            "queryset": issue_queryset,
            "total_count_queryset": total_issue_queryset,
            "on_results": lambda issues: issue_on_results(group_by=group_by, issues=issues, sub_group_by=sub_group_by),
            "group_by_fields": group_values(group_by),
            "group_by_field_name": group_by,
            "count_filter": COUNT_FILTER,
        }
        if sub_group_by:
            return self.paginate(
                paginator_cls=SubGroupedOffsetPaginator,
                sub_group_by_fields=group_values(sub_group_by),
                sub_group_by_field_name=sub_group_by,
                **common,
            )
        return self.paginate(paginator_cls=GroupedOffsetPaginator, **common)


class SferaViewSet(AtlanteWorkspaceIssuesViewSet):
    """The Sfera di cristallo (compito 03, pezzo 4): the open tasks of everybody, and the ones closed this month, with
    the fields of the board card and their moment. Only for who is admin or project manager."""

    def card_rows(self, issue_queryset):
        """The tasks as Plane's lists give them (with Atlante's fields of the card), by delivery."""
        # A fixed order: the most late first, then by delivery, then by code (prova del pezzo 9, segnalazione 5).
        issue_queryset = self.apply_annotations(issue_queryset).order_by(
            F("target_date").asc(nulls_last=True), "project__identifier", "sequence_id"
        )
        issue_queryset = issue_queryset_grouper(queryset=issue_queryset, group_by=None, sub_group_by=None)
        return _with_client(lambda issues: issue_on_results(issues=issues, group_by=None, sub_group_by=None))(
            issue_queryset
        )

    @method_decorator(gzip_page)
    @allow_permission(allowed_roles=[ROLE.ADMIN, ROLE.MEMBER], level="WORKSPACE")
    def board(self, request, slug):
        workspace = Workspace.objects.get(slug=slug)
        if not can_see(workspace, request.user):
            return Response(
                {"error": "La Sfera di cristallo la vedono l'amministratore e i project manager."},
                status=status.HTTP_403_FORBIDDEN,
            )
        # An admin sees the work of every project: a member of the ones they are not in yet (workspace_admins.py).
        admins_in_every_project(workspace.id, member_ids=[request.user.id])
        day = today()
        month = start_of(day.replace(day=1))
        issue_queryset = self.filter_queryset(self.get_queryset())
        issue_queryset = issue_queryset.filter(**issue_filters(request.query_params, "GET"))
        issue_queryset = (
            issue_queryset.filter(self._get_project_permission_filters())
            .exclude(state__group__in=("cancelled", "triage"))
            .filter(Q(completed_at__isnull=True) | Q(completed_at__gte=month) | ~Q(state__group="completed"))
        )
        rows = self.card_rows(issue_queryset)
        moments = moments_of_states({row["state_id"] for row in rows})
        for row in rows:
            row["atlante_moment"] = moments.get(row["state_id"])
        rows = [row for row in rows if row["atlante_moment"]]
        # The Board by phase (pezzo 9): the column of each task, the path of every kind of work and, for each
        # project, the phase a card left on a column goes to. Only of the tasks and projects the person sees.
        column_of, paths, targets = phase_board(rows, WORK_TYPE_FIELD)
        for row in rows:
            row["atlante_phase"] = column_of.get(row["state_id"])
        admin = WorkspaceMember.objects.filter(workspace=workspace, member=request.user, is_active=True, role=20)
        return Response(
            {
                "today": day.isoformat(),
                "admin": admin.exists(),
                "followed_project_ids": [str(project_id) for project_id in followed_projects(workspace, request.user)],
                "issues": rows,
                "phases": paths,
                "phase_states": targets,
            },
            status=status.HTTP_200_OK,
        )

    @method_decorator(gzip_page)
    @allow_permission(allowed_roles=[ROLE.ADMIN, ROLE.MEMBER, ROLE.GUEST], level="WORKSPACE")
    def your_work(self, request, slug, user_id):
        """Il tuo lavoro, view Board (pezzo 4): the tasks where the person has a part, each once, in the column of
        its moment. Finished today: done. Otherwise their turn, then on the way (a later phase is theirs: on the
        way even if they did a part before), then done this month."""
        workspace = Workspace.objects.get(slug=slug)
        member = WorkspaceMember.objects.filter(workspace=workspace, member_id=user_id, is_active=True).first()
        if member is None:
            return Response({"error": "Persona non trovata."}, status=status.HTTP_404_NOT_FOUND)
        person, day = member.member, today()
        month = day.replace(day=1)
        done = {str(task_id): when for task_id, when in finished_parts(workspace, person).items() if when >= month}
        done_today = {task_id for task_id, when in done.items() if when == day}
        closed_by = {str(task_id): name for task_id, name in closed_by_others(workspace, person).items()}
        mine = [row["id"] for row in person_rows(workspace, person, day, with_pass=False)]
        coming = [row["id"] for row in coming_rows(workspace, person, day, mine)]
        parts = {task_id: "fatta" for task_id in done}
        for task_id in reversed(coming):
            parts[task_id] = "arrivo"
        for task_id in mine:
            parts[task_id] = "adesso"
        for task_id in done_today:
            parts[task_id] = "fatta"
        issue_queryset = self.filter_queryset(self.get_queryset()).filter(id__in=list(parts))
        issue_queryset = issue_queryset.filter(self._get_project_permission_filters())
        rows = self.card_rows(issue_queryset)
        moments = moments_of_states({row["state_id"] for row in rows})
        for row in rows:
            row["atlante_moment"] = moments.get(row["state_id"])
            row["atlante_part"] = parts[str(row["id"])]
            row["atlante_done_on"] = done[str(row["id"])].isoformat() if row["atlante_part"] == "fatta" else None
            row["atlante_done_by"] = closed_by.get(str(row["id"])) if row["atlante_part"] == "fatta" else None
        return Response(
            {"today": day.isoformat(), "issues": [row for row in rows if row["atlante_moment"]]},
            status=status.HTTP_200_OK,
        )
