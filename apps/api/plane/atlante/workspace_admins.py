# Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""The admins of the workspace are members of every project (Rick, 1 November 2026). Plane shows the tasks of a
project only to its members, also to an admin: without this, the Sfera di cristallo, the Home and the project pages
of an admin would miss the projects they did not create or join.

It happens at every visit of an admin, before the Sfera asks for its data (SferaAccessEndpoint, the board and the
calendar of the Sfera), and once for the projects already there (migration 0014). Not inside Plane's own flows
(creating a project, changing a role): Plane's security tests check them for an admin who is not a member."""

from django.utils import timezone

from plane.db.models import Project, ProjectMember, ProjectUserProperty, WorkspaceMember

ADMIN = 20  # ROLE.ADMIN of Plane, in the workspace and in the project


def admins_in_every_project(workspace_id, project_ids=None, member_ids=None):
    """Every active admin of the workspace (only `member_ids`, if given) becomes an active member of every project
    of the workspace (only `project_ids`, if given), as Plane's "Unisciti al progetto" does: as admin of the project,
    back in if they had left, with the project properties. Who is already a member keeps their role. It does
    nothing twice; returns how many memberships it added."""
    admins = WorkspaceMember.objects.filter(workspace_id=workspace_id, is_active=True, role=ADMIN)
    if member_ids is not None:
        admins = admins.filter(member_id__in=member_ids)
    admin_ids = list(admins.values_list("member_id", flat=True))
    projects = Project.objects.filter(workspace_id=workspace_id)
    if project_ids is not None:
        projects = projects.filter(id__in=project_ids)
    project_ids = list(projects.values_list("id", flat=True))
    if not admin_ids or not project_ids:
        return 0
    memberships = ProjectMember.objects.filter(project_id__in=project_ids, member_id__in=admin_ids)
    memberships.filter(is_active=False).update(is_active=True, role=ADMIN, updated_at=timezone.now())
    present = set(memberships.values_list("project_id", "member_id"))
    missing = [(project_id, member_id) for project_id in project_ids for member_id in admin_ids]
    missing = [pair for pair in missing if pair not in present]
    if not missing:
        return 0
    ProjectMember.objects.bulk_create(
        [
            ProjectMember(project_id=project_id, member_id=member_id, role=ADMIN, workspace_id=workspace_id)
            for project_id, member_id in missing
        ],
        ignore_conflicts=True,
    )
    ProjectUserProperty.objects.bulk_create(
        [
            ProjectUserProperty(project_id=project_id, user_id=member_id, workspace_id=workspace_id)
            for project_id, member_id in missing
        ],
        ignore_conflicts=True,
    )
    return len(missing)
