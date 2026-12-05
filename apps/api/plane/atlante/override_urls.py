# Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Plane addresses that Atlante answers itself, with a class that extends Plane's.

Registered before Plane's "api/" (plane/urls.py), so these win; everything else stays Plane's.
- the workspace's "all work items", which here can also have groups (see plane/atlante/workspace_issues.py);
- the publication of a project on the web, which Atlante refuses (see plane/atlante/publishing.py);
- Plane's views of the workspace, without the saved views of the Sfera di cristallo, which only who sees the Sfera
  lists and opens (see plane/atlante/sfera_views.py).
"""

from django.urls import path

from plane.atlante.publishing import AtlanteDeployBoardViewSet
from plane.atlante.sfera_views import AtlanteWorkspaceViewViewSet
from plane.atlante.workspace_issues import AtlanteWorkspaceIssuesViewSet

urlpatterns = [
    path(
        "workspaces/<str:slug>/issues/",
        AtlanteWorkspaceIssuesViewSet.as_view({"get": "list"}),
        name="atlante-global-view-issues",
    ),
    path(
        "workspaces/<str:slug>/projects/<uuid:project_id>/project-deploy-boards/",
        AtlanteDeployBoardViewSet.as_view({"get": "list", "post": "create"}),
        name="atlante-project-deploy-board",
    ),
    path(
        "workspaces/<str:slug>/projects/<uuid:project_id>/project-deploy-boards/<uuid:pk>/",
        AtlanteDeployBoardViewSet.as_view({"get": "retrieve", "patch": "partial_update", "delete": "destroy"}),
        name="atlante-project-deploy-board",
    ),
    path(
        "workspaces/<str:slug>/views/",
        AtlanteWorkspaceViewViewSet.as_view({"get": "list", "post": "create"}),
        name="atlante-global-view",
    ),
    path(
        "workspaces/<str:slug>/views/<uuid:pk>/",
        # Without PUT: Plane routes it to an action its views do not have, and refuses it.
        AtlanteWorkspaceViewViewSet.as_view({"get": "retrieve", "patch": "partial_update", "delete": "destroy"}),
        name="atlante-global-view",
    ),
]
