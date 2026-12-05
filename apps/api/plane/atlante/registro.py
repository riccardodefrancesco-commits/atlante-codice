# Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""The register of who did what outside the tasks (security reviewer, fine 0.5, point 7): one line for each action,
with the person as author. The tasks keep theirs in Plane's history (IssueActivity)."""

from plane.atlante.models import WorkspaceLog


def write(workspace, actor, action, detail="", project=None):
    WorkspaceLog.objects.create(
        workspace=workspace,
        project=project,
        actor=actor if getattr(actor, "is_authenticated", False) else None,
        action=action,
        detail=detail[:2000],
    )
