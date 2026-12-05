# Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Atlante endpoints for the interface, under /api/atlante/."""

from django.urls import path

from plane.atlante.workspace_issues import SferaViewSet
from plane.atlante.duplicate_views import (
    ProjectDuplicateEndpoint,
    TaskDuplicateEndpoint,
    TaskDuplicateUndoEndpoint,
)
from plane.atlante.notification_views import NotificheContoEndpoint, NotificheEndpoint, NotificheLetteEndpoint
from plane.atlante.home_views import (
    AssignMenuEndpoint,
    HomeEndpoint,
    ProjectCalendarEndpoint,
    SferaAccessEndpoint,
    SferaCalendarEndpoint,
    YourWorkCalendarEndpoint,
    YourWorkEndpoint,
)
from plane.atlante.phase_views import (
    HomeTasksEndpoint,
    ProjectRolesEndpoint,
    ProjectTemplateEndpoint,
    TaskApprovalEndpoint,
    TaskMaterialsEndpoint,
    TaskReviewsEndpoint,
    TaskSheetEndpoint,
    TaskChoicesEndpoint,
    TaskClosingEndpoint,
    PreferencesEndpoint,
    TemplatesEndpoint,
)
from plane.atlante.projects_views import ClientImageEndpoint, ProjectsListEndpoint
from plane.atlante.sfera_views import SferaProjectsEndpoint, SferaViewEndpoint, SferaViewsEndpoint
from plane.atlante.views import (
    BrowserErrorEndpoint,
    ClientArchiveEndpoint,
    ClientDetailEndpoint,
    ClientEndpoint,
    ClientIssuesEndpoint,
    ClientProjectsEndpoint,
    ClientRestoreEndpoint,
    IssueClientEndpoint,
    ProjectClientEndpoint,
    ProjectClientMapEndpoint,
    ProjectCodeEndpoint,
)

urlpatterns = [
    path("workspaces/<str:slug>/notifiche/", NotificheEndpoint.as_view(), name="atlante-notifiche"),
    path("workspaces/<str:slug>/notifiche/lette/", NotificheLetteEndpoint.as_view(), name="atlante-notifiche-lette"),
    path("workspaces/<str:slug>/notifiche/conto/", NotificheContoEndpoint.as_view(), name="atlante-notifiche-conto"),
    path("workspaces/<str:slug>/clients/", ClientEndpoint.as_view(), name="atlante-clients"),
    path("workspaces/<str:slug>/clients/<uuid:pk>/", ClientDetailEndpoint.as_view(), name="atlante-client"),
    path(
        "workspaces/<str:slug>/clients/<uuid:pk>/archive/",
        ClientArchiveEndpoint.as_view(),
        name="atlante-client-archive",
    ),
    path(
        "workspaces/<str:slug>/clients/<uuid:pk>/restore/",
        ClientRestoreEndpoint.as_view(),
        name="atlante-client-restore",
    ),
    path(
        "workspaces/<str:slug>/clients/<uuid:pk>/projects/",
        ClientProjectsEndpoint.as_view(),
        name="atlante-client-projects",
    ),
    path(
        "workspaces/<str:slug>/clients/<uuid:pk>/issues/",
        ClientIssuesEndpoint.as_view(),
        name="atlante-client-issues",
    ),
    path("workspaces/<str:slug>/project-clients/", ProjectClientMapEndpoint.as_view(), name="atlante-project-clients"),
    path(
        "workspaces/<str:slug>/clients/<uuid:pk>/immagini/<str:kind>/",
        ClientImageEndpoint.as_view(),
        name="atlante-client-image",
    ),
    path("workspaces/<str:slug>/progetti/", ProjectsListEndpoint.as_view(), name="atlante-projects-list"),
    path("workspaces/<str:slug>/project-code/", ProjectCodeEndpoint.as_view(), name="atlante-project-code"),
    path("workspaces/<str:slug>/da-assegnare/", HomeTasksEndpoint.as_view(), name="atlante-home-tasks"),
    path("workspaces/<str:slug>/home/", HomeEndpoint.as_view(), name="atlante-home"),
    path(
        "workspaces/<str:slug>/home/assegna/<uuid:issue_id>/", AssignMenuEndpoint.as_view(), name="atlante-assign-menu"
    ),
    path("workspaces/<str:slug>/il-tuo-lavoro/<uuid:user_id>/", YourWorkEndpoint.as_view(), name="atlante-your-work"),
    path("workspaces/<str:slug>/sfera/", SferaViewSet.as_view({"get": "board"}), name="atlante-sfera"),
    path("workspaces/<str:slug>/sfera/accesso/", SferaAccessEndpoint.as_view(), name="atlante-sfera-access"),
    path("workspaces/<str:slug>/sfera/viste/", SferaViewsEndpoint.as_view(), name="atlante-sfera-views"),
    path("workspaces/<str:slug>/sfera/viste/<uuid:pk>/", SferaViewEndpoint.as_view(), name="atlante-sfera-view"),
    path("workspaces/<str:slug>/sfera/progetti/", SferaProjectsEndpoint.as_view(), name="atlante-sfera-projects"),
    path("workspaces/<str:slug>/sfera/calendario/", SferaCalendarEndpoint.as_view(), name="atlante-sfera-calendar"),
    path(
        "workspaces/<str:slug>/il-tuo-lavoro/<uuid:user_id>/bacheca/",
        SferaViewSet.as_view({"get": "your_work"}),
        name="atlante-your-work-board",
    ),
    path(
        "workspaces/<str:slug>/il-tuo-lavoro/<uuid:user_id>/calendario/",
        YourWorkCalendarEndpoint.as_view(),
        name="atlante-your-work-calendar",
    ),
    path(
        "workspaces/<str:slug>/projects/<uuid:project_id>/calendario/",
        ProjectCalendarEndpoint.as_view(),
        name="atlante-project-calendar",
    ),
    path("workspaces/<str:slug>/modelli/", TemplatesEndpoint.as_view(), name="atlante-templates"),
    path("errori/", BrowserErrorEndpoint.as_view(), name="atlante-browser-errors"),
    path(
        "workspaces/<str:slug>/projects/<uuid:project_id>/client/",
        ProjectClientEndpoint.as_view(),
        name="atlante-project-client",
    ),
    path(
        "workspaces/<str:slug>/projects/<uuid:project_id>/issues/<uuid:issue_id>/client/",
        IssueClientEndpoint.as_view(),
        name="atlante-issue-client",
    ),
    path(
        "workspaces/<str:slug>/projects/<uuid:project_id>/modello/",
        ProjectTemplateEndpoint.as_view(),
        name="atlante-project-template",
    ),
    path(
        "workspaces/<str:slug>/projects/<uuid:project_id>/ruoli/",
        ProjectRolesEndpoint.as_view(),
        name="atlante-project-roles",
    ),
    path(
        "workspaces/<str:slug>/projects/<uuid:project_id>/issues/<uuid:issue_id>/scelte/",
        TaskChoicesEndpoint.as_view(),
        name="atlante-task-choices",
    ),
    path(
        "workspaces/<str:slug>/projects/<uuid:project_id>/issues/<uuid:issue_id>/approvazione/",
        TaskApprovalEndpoint.as_view(),
        name="atlante-task-approval",
    ),
    path(
        "workspaces/<str:slug>/projects/<uuid:project_id>/issues/<uuid:issue_id>/materiali/",
        TaskMaterialsEndpoint.as_view(),
        name="atlante-task-materials",
    ),
    path(
        "workspaces/<str:slug>/projects/<uuid:project_id>/issues/<uuid:issue_id>/revisioni/",
        TaskReviewsEndpoint.as_view(),
        name="atlante-task-reviews",
    ),
    path(
        "workspaces/<str:slug>/projects/<uuid:project_id>/issues/<uuid:issue_id>/scheda/",
        TaskSheetEndpoint.as_view(),
        name="atlante-task-sheet",
    ),
    path(
        "workspaces/<str:slug>/projects/<uuid:project_id>/issues/<uuid:issue_id>/chiusura/",
        TaskClosingEndpoint.as_view(),
        name="atlante-task-closing",
    ),
    path("preferenze/", PreferencesEndpoint.as_view(), name="atlante-preferences"),
    # Duplicare task e progetti (compito 03, pezzo 8)
    path(
        "workspaces/<str:slug>/projects/<uuid:project_id>/issues/<uuid:issue_id>/duplica/",
        TaskDuplicateEndpoint.as_view(),
        name="atlante-task-duplicate",
    ),
    path(
        "workspaces/<str:slug>/projects/<uuid:project_id>/issues/<uuid:issue_id>/duplica/annulla/",
        TaskDuplicateUndoEndpoint.as_view(),
        name="atlante-task-duplicate-undo",
    ),
    path(
        "workspaces/<str:slug>/projects/<uuid:project_id>/duplica/",
        ProjectDuplicateEndpoint.as_view(),
        name="atlante-project-duplicate",
    ),
]
