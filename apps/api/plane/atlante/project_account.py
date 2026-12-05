# Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""The Account of a project (decision of 28 October, compito 03): chosen in the Nuovo progetto window, never
put there by Atlante. It is the responsible person of the tasks: without one, the notice of a task "da
assegnare" reaches nobody. Plane's create view reads it from "atlante_account" and checks it before anything
is created; Plane's own clients, which do not send the field, keep Plane's behaviour."""

from django.core.exceptions import ValidationError

from plane.atlante.models import ProjectRole
from plane.atlante.phases import TEAM_ROLE
from plane.atlante.project_templates import RESPONSIBLE_ROLE
from plane.db.models import ProjectMember, WorkspaceMember

FIELD = "atlante_account"
MISSING = "Scegli l'Account del progetto: è il responsabile delle task."
NOT_TEAM = "L'Account deve essere una persona del team, non un ospite."


def chosen_account(workspace, data):
    """(person id, None) for a person of the team of the workspace; (None, error) for a missing or wrong
    choice; (None, None) when the request does not carry the field."""
    if FIELD not in data:
        return None, None
    member_id = data.get(FIELD)
    if not member_id:
        return None, MISSING
    try:
        is_team = WorkspaceMember.objects.filter(
            workspace=workspace, member_id=member_id, is_active=True, role__gte=TEAM_ROLE
        ).exists()
    except (ValueError, TypeError, ValidationError):
        is_team = False
    return (str(member_id), None) if is_team else (None, NOT_TEAM)


def give_account(project, member_id):
    """The Account in the project: a member if not one already (the creator and the lead are admins), then
    in the Account role."""
    if not ProjectMember.objects.filter(project=project, member_id=member_id).exists():
        ProjectMember.objects.create(
            project=project, member_id=member_id, role=TEAM_ROLE, workspace_id=project.workspace_id
        )
    ProjectRole.objects.get_or_create(project=project, role=RESPONSIBLE_ROLE, member_id=member_id)
