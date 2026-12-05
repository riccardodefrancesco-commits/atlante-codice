# Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""The addresses of "Duplica" (compito 03, pezzo 8). Every permission is checked here, on the server:
- a task is duplicated by who can create tasks in the project where the copy is born (Plane: admins and members of
  the project, never guests), and only from a project they are a member of;
- "Annulla" is of who made the copy;
- a project is duplicated by who can create projects (Plane: admins and members of the workspace) and is of the
  team of the project it comes from.
The permissions by profile arrive with the 0.6 (zeta3-progetti, docs/proposta-persone-e-permessi.md)."""

from rest_framework import status
from rest_framework.response import Response

from plane.app.permissions import ROLE, allow_permission
from plane.app.views.base import BaseAPIView
from plane.atlante import duplicate
from plane.db.models import Issue, Project

TASK_NOT_FOUND = {"error": "Task non trovata."}
PROJECT_NOT_FOUND = {"error": "Progetto non trovato."}
NOT_IN_TEAM = {"error": "In questo progetto non puoi creare task."}


def _task(slug, project_id, issue_id):
    return (
        Issue.issue_objects.filter(workspace__slug=slug, project_id=project_id, pk=issue_id)
        .select_related("project", "state")
        .first()
    )


def _refused(error):
    body = {"error": str(error)}
    if error.field:
        body["field"] = error.field
    return Response(body, status=error.status)


class TaskDuplicateHandlers:
    """GET: the projects of "Duplica in un altro progetto". POST: the copy, in the same project or, with
    {"progetto": id}, in one of those. Nothing else is read from the request."""

    @allow_permission([ROLE.ADMIN, ROLE.MEMBER], level="PROJECT")
    def get(self, request, slug, project_id, issue_id):
        issue = _task(slug, project_id, issue_id)
        if issue is None:
            return Response(TASK_NOT_FOUND, status=status.HTTP_404_NOT_FOUND)
        if not duplicate.can_create_tasks(issue.project_id, request.user):
            return Response(NOT_IN_TEAM, status=status.HTTP_403_FORBIDDEN)
        return Response(
            {"kind": duplicate.kind_name(issue), "projects": duplicate.other_projects(issue, request.user)},
            status=status.HTTP_200_OK,
        )

    @allow_permission([ROLE.ADMIN, ROLE.MEMBER], level="PROJECT")
    def post(self, request, slug, project_id, issue_id):
        issue = _task(slug, project_id, issue_id)
        if issue is None:
            return Response(TASK_NOT_FOUND, status=status.HTTP_404_NOT_FOUND)
        # Plane lets an admin of the workspace through also where they are a guest of the project: here it takes
        # somebody of the team of the project the task is in (security reviewer, pezzo 8).
        if not duplicate.can_create_tasks(issue.project_id, request.user):
            return Response(NOT_IN_TEAM, status=status.HTTP_403_FORBIDDEN)
        target = issue.project
        chosen = request.data.get("progetto")
        if chosen is not None and str(chosen) != str(project_id):
            allowed = {project["id"] for project in duplicate.other_projects(issue, request.user)}
            if not duplicate.is_id(chosen) or chosen not in allowed:
                return Response(
                    {"error": "In quel progetto non puoi duplicare questa task."}, status=status.HTTP_403_FORBIDDEN
                )
            target = Project.objects.get(pk=chosen, workspace__slug=slug)
        if not duplicate.can_create_tasks(target.id, request.user):
            return Response(NOT_IN_TEAM, status=status.HTTP_403_FORBIDDEN)
        try:
            copy = duplicate.duplicate_task(issue, request.user, target)
        except duplicate.DuplicateError as error:
            return _refused(error)
        return Response(duplicate.copy_payload(copy, issue), status=status.HTTP_201_CREATED)


class TaskDuplicateUndoHandlers:
    """POST: "Annulla" of the notice and "Annulla la copia" of the menu, on the copy. Only who made it, while nobody
    has worked on it. GET: {"can": true} when the menu of the task offers it to this person (for the sheet, which
    does not come from a list)."""

    @allow_permission([ROLE.ADMIN, ROLE.MEMBER], level="PROJECT")
    def get(self, request, slug, project_id, issue_id):
        copy = _task(slug, project_id, issue_id)
        if copy is None:
            return Response(TASK_NOT_FOUND, status=status.HTTP_404_NOT_FOUND)
        return Response({"can": duplicate.can_undo(copy, request.user)}, status=status.HTTP_200_OK)

    @allow_permission([ROLE.ADMIN, ROLE.MEMBER], level="PROJECT")
    def post(self, request, slug, project_id, issue_id):
        copy = _task(slug, project_id, issue_id)
        if copy is None:
            return Response(TASK_NOT_FOUND, status=status.HTTP_404_NOT_FOUND)
        try:
            removed = duplicate.undo_copy(copy, request.user)
        except duplicate.DuplicateError as error:
            return _refused(error)
        return Response({"removed": removed}, status=status.HTTP_200_OK)


class ProjectDuplicateHandlers:
    """GET: what the window "Duplica progetto" shows. POST: the new project, from {"nome", "cliente", "codice",
    "ruoli", "sezioni", "etichette", "task", "account"}: the fields are read one by one, nothing else counts."""

    def _source(self, request, slug, project_id):
        project = Project.objects.filter(workspace__slug=slug, pk=project_id, archived_at__isnull=True).first()
        if project is None or not duplicate.can_create_tasks(project.id, request.user):
            return None
        return project

    @allow_permission([ROLE.ADMIN, ROLE.MEMBER], level="WORKSPACE")
    def get(self, request, slug, project_id):
        project = self._source(request, slug, project_id)
        if project is None:
            return Response(PROJECT_NOT_FOUND, status=status.HTTP_404_NOT_FOUND)
        return Response(duplicate.project_form(project, request.user), status=status.HTTP_200_OK)

    @allow_permission([ROLE.ADMIN, ROLE.MEMBER], level="WORKSPACE")
    def post(self, request, slug, project_id):
        project = self._source(request, slug, project_id)
        if project is None:
            return Response(PROJECT_NOT_FOUND, status=status.HTTP_404_NOT_FOUND)
        if not duplicate.can_create_projects(project.workspace_id, request.user):
            return Response({"error": "Non puoi creare progetti."}, status=status.HTTP_403_FORBIDDEN)
        data = request.data if isinstance(request.data, dict) else {}
        choices, errors = duplicate.check_project_copy(project, data)
        if errors:
            return Response({"errors": errors}, status=status.HTTP_400_BAD_REQUEST)
        try:
            new, tasks = duplicate.duplicate_project(project, request.user, choices)
        except duplicate.DuplicateError as error:
            return _refused(error)
        return Response(
            {"id": str(new.id), "name": new.name, "identifier": new.identifier, "tasks": tasks},
            status=status.HTTP_201_CREATED,
        )


class TaskDuplicateEndpoint(TaskDuplicateHandlers, BaseAPIView):
    pass


class TaskDuplicateUndoEndpoint(TaskDuplicateUndoHandlers, BaseAPIView):
    pass


class ProjectDuplicateEndpoint(ProjectDuplicateHandlers, BaseAPIView):
    pass
