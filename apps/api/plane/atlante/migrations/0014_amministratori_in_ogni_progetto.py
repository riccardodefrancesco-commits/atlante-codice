# Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

from django.db import migrations
from django.utils import timezone

ADMIN = 20


def admins_in_every_project(apps, schema_editor):
    """The admins of each workspace become members of every project of it, once, for the projects already there
    (Rick, 1 November 2026; afterwards plane/atlante/workspace_admins.py does it). As Plane's "Unisciti al progetto":
    admin of the project, back in if they had left, with the project properties; who is a member keeps their role."""
    WorkspaceMember = apps.get_model("db", "WorkspaceMember")
    Project = apps.get_model("db", "Project")
    ProjectMember = apps.get_model("db", "ProjectMember")
    ProjectUserProperty = apps.get_model("db", "ProjectUserProperty")
    admins = WorkspaceMember.objects.filter(is_active=True, role=ADMIN, deleted_at__isnull=True)
    for workspace_id in set(admins.values_list("workspace_id", flat=True)):
        admin_ids = list(admins.filter(workspace_id=workspace_id).values_list("member_id", flat=True))
        project_ids = list(
            Project.objects.filter(workspace_id=workspace_id, deleted_at__isnull=True).values_list("id", flat=True)
        )
        memberships = ProjectMember.objects.filter(
            project_id__in=project_ids, member_id__in=admin_ids, deleted_at__isnull=True
        )
        memberships.filter(is_active=False).update(is_active=True, role=ADMIN, updated_at=timezone.now())
        present = set(memberships.values_list("project_id", "member_id"))
        missing = [(p, m) for p in project_ids for m in admin_ids if (p, m) not in present]
        ProjectMember.objects.bulk_create(
            [ProjectMember(project_id=p, member_id=m, role=ADMIN, workspace_id=workspace_id) for p, m in missing],
            ignore_conflicts=True,
        )
        ProjectUserProperty.objects.bulk_create(
            [ProjectUserProperty(project_id=p, user_id=m, workspace_id=workspace_id) for p, m in missing],
            ignore_conflicts=True,
        )


class Migration(migrations.Migration):
    dependencies = [
        ("atlante", "0013_home_widget_di_plane"),
        ("db", "0125_reset_project_deploy_board_identity"),
    ]

    operations = [migrations.RunPython(admins_in_every_project, migrations.RunPython.noop)]
