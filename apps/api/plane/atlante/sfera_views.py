# Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""The saved views of the Sfera di cristallo (compito 03, pezzo 9; docs/proposta-bacheca-di-reparto.md of
zeta3-progetti): for example "Produzione video", the Sfera with one kind of work, the real phases as columns and
the rows by person.

A view is one of Plane's views of the workspace (name, Plane's "Filtri", who made it, private or not) with a row of
ours (SferaView) that holds what the Sfera adds. The rules, all checked here on the server:

- only who sees the Sfera (admin of the workspace, project manager) lists, opens and makes views;
- "Solo io": only who made it; "Chi vede la Sfera": everybody who sees the Sfera;
- who made a view changes it and takes it away, and so does the admin of the workspace for the views they see;
- "Tutto il lavoro" is the Sfera itself: it is not a row, so nobody takes it away;
- a view is only a way of looking: the tasks come from the Sfera's own address, which gives each person only the
  tasks they can already see, whoever made the view;
- Plane's own addresses and pages of the views never show a view of the Sfera (AtlanteWorkspaceViewViewSet): who
  does not see the Sfera does not open one, not even with its link, and cannot keep one among the favorites (one
  line in Plane's plane/app/serializers/favorite.py);
- a person makes at most VIEWS_MAX views.

Release 0.5: "Chi la vede" is "Solo io" or "Chi vede la Sfera". The choice by name, "Mettila nel loro menu" and the
section Viste in the page of a person come with the permissions of the 0.6."""

import json
import uuid

from django.db import transaction
from django.db.models import Q
from rest_framework import status
from rest_framework.response import Response

from plane.app.permissions import ROLE, allow_permission
from plane.app.views.base import BaseAPIView
from plane.app.views.view.base import WorkspaceViewViewSet
from plane.atlante import registro
from plane.atlante.models import Client, ProjectClient, ProjectTemplate, SferaView, TaskType
from plane.atlante.project_templates import TEMPLATES, WORK_TYPES
from plane.atlante.sfera import can_see, phase_targets
from plane.db.models import Issue, IssueView, ProjectMember, UserFavorite, Workspace, WorkspaceMember

NOT_FOR_YOU = {"error": "La Sfera di cristallo la vedono l'amministratore e i project manager."}
VIEW_NOT_FOUND = {"error": "Vista non trovata."}
NOT_YOURS = {"error": "Una vista la modifica o la elimina chi l'ha creata, oppure l'amministratore."}

# The name of the Sfera without a view: no saved view takes it.
ALL_WORK = "tutto il lavoro"
NAME_MAX = 80
# Plane's "Filtri" of a view, as text: more than this is not a filter a person made by hand.
FILTERS_MAX = 20_000
LIST_MAX = 200
# The views a person can make: the menu is for a handful of them, and the list is sent whole at every visit.
VIEWS_MAX = 50
TOO_MANY = {"error": f"Hai già {VIEWS_MAX} viste: eliminane una prima di crearne un'altra."}

PRIVATE, SHARED = "io", "sfera"
ACCESS = {PRIVATE: 0, SHARED: 1}

LAYOUTS = ("bacheca", "elenco", "calendario", "tabella")
COLUMNS = ("momenti", "fasi")
ROWS = ("cliente", "persona", "tipo", "progetto", "nessuna")
GROUPS = ("cliente", "persona", "tipo", "progetto", "momento")
DELIVERIES = ("tutte", "ritardo", "oggi", "settimana", "prossima")
# What a view remembers of the Sfera, with the value of the Sfera at the start.
DEFAULTS = {
    "layout": "bacheca",
    "columns": "momenti",
    "rows": "cliente",
    "groups": "cliente",
    "executor": None,
    "clients": [],
    "workType": None,
    "delivery": "tutte",
    "onlyFollowed": None,
    "closedPhases": [],
}


class Refused(Exception):
    """What the person sent is not a view: the sentence says why."""


def _uuid(value, what):
    try:
        return str(uuid.UUID(str(value)))
    except (ValueError, AttributeError, TypeError):
        raise Refused(f"{what}: valore non valido.") from None


def _choice(value, choices, what):
    if value not in choices:
        raise Refused(f"{what}: valore non valido.")
    return value


def clean_settings(workspace, data):
    """The choices of a view, one by one: what is not in the list is not read, what is not valid is refused."""
    if not isinstance(data, dict):
        raise Refused("Le scelte della vista non sono valide.")
    settings = dict(DEFAULTS)
    settings["layout"] = _choice(data.get("layout", "bacheca"), LAYOUTS, "Come la mostra")
    settings["columns"] = _choice(data.get("columns", "momenti"), COLUMNS, "Colonne")
    settings["rows"] = _choice(data.get("rows", "cliente"), ROWS, "Righe per")
    settings["groups"] = _choice(data.get("groups", "cliente"), GROUPS, "Raggruppa per")
    settings["delivery"] = _choice(data.get("delivery", "tutte"), DELIVERIES, "Consegna")
    work_type = data.get("workType")
    if work_type is not None:
        _choice(work_type, tuple(WORK_TYPES), "Tipo di lavoro")
    settings["workType"] = work_type
    # The columns by phase are of one kind of work only: without it, the moments.
    if work_type is None:
        settings["columns"] = "momenti"
    executor = data.get("executor")
    if executor is not None:
        executor = _uuid(executor, "Persona")
        if not WorkspaceMember.objects.filter(workspace=workspace, member_id=executor, is_active=True).exists():
            raise Refused("Persona: non è in questo spazio di lavoro.")
    settings["executor"] = executor
    clients = data.get("clients") or []
    if not isinstance(clients, list) or len(clients) > LIST_MAX:
        raise Refused("Clienti: valore non valido.")
    clients = list(dict.fromkeys(_uuid(client, "Clienti") for client in clients))
    known = Client.objects.filter(workspace=workspace, id__in=clients).count()
    if known != len(clients):
        raise Refused("Clienti: uno dei clienti non è di questo spazio di lavoro.")
    settings["clients"] = clients
    only_followed = data.get("onlyFollowed")
    if only_followed not in (None, True, False):
        raise Refused("Solo i clienti che segui: valore non valido.")
    settings["onlyFollowed"] = only_followed
    closed = data.get("closedPhases") or []
    if (
        not isinstance(closed, list)
        or len(closed) > LIST_MAX
        or any(not isinstance(phase, str) or len(phase) > 120 for phase in closed)
    ):
        raise Refused("Fasi chiuse: valore non valido.")
    settings["closedPhases"] = list(dict.fromkeys(closed))
    return settings


def clean_filters(data):
    """Plane's "Filtri" of the view: kept as Plane's own lists send them; read, when the view is opened, by Plane's
    own filter, which refuses what it does not know."""
    if data in (None, ""):
        return {}
    if not isinstance(data, dict) or len(json.dumps(data)) > FILTERS_MAX:
        raise Refused("I filtri della vista non sono validi.")
    return data


def clean_name(workspace, user, name, but=None):
    name = " ".join(str(name or "").split())
    if not name:
        raise Refused("Dai un nome alla vista.")
    if len(name) > NAME_MAX:
        raise Refused(f"Il nome è troppo lungo: al massimo {NAME_MAX} caratteri.")
    taken = visible_views(workspace, user).filter(name__iexact=name)
    if but is not None:
        taken = taken.exclude(pk=but.pk)
    if name.lower() == ALL_WORK or taken.exists():
        raise Refused("C'è già una vista con questo nome.")
    return name


def clean_access(value):
    return ACCESS[_choice(value, tuple(ACCESS), "Chi la vede")]


def visible_views(workspace, user):
    """The views of the Sfera the person sees: their own and the ones for who sees the Sfera."""
    return IssueView.objects.filter(
        Q(owned_by=user) | Q(access=ACCESS[SHARED]),
        workspace=workspace,
        project__isnull=True,
        atlante_sfera__isnull=False,
    )


def is_workspace_admin(workspace, user):
    return WorkspaceMember.objects.filter(
        workspace=workspace, member=user, is_active=True, role=ROLE.ADMIN.value
    ).exists()


def view_row(view, user, admin):
    mine = view.owned_by_id == user.id
    return {
        "id": str(view.id),
        "name": view.name,
        "access": SHARED if view.access == ACCESS[SHARED] else PRIVATE,
        "owner_id": str(view.owned_by_id),
        "mine": mine,
        "can_edit": mine or admin,
        "settings": {**DEFAULTS, **(view.atlante_sfera.settings or {})},
        "filters": view.rich_filters or {},
    }


class SferaViewsEndpoint(BaseAPIView):
    """GET: the saved views of the Sfera the person sees. POST: a new one ("Nuova vista", "Salva come nuova vista",
    "Duplica"). Only for who sees the Sfera."""

    @allow_permission([ROLE.ADMIN, ROLE.MEMBER], level="WORKSPACE")
    def get(self, request, slug):
        workspace = Workspace.objects.get(slug=slug)
        if not can_see(workspace, request.user):
            return Response(NOT_FOR_YOU, status=status.HTTP_403_FORBIDDEN)
        admin = is_workspace_admin(workspace, request.user)
        views = visible_views(workspace, request.user).select_related("atlante_sfera").order_by("created_at")
        return Response(
            {"views": [view_row(view, request.user, admin) for view in views]}, status=status.HTTP_200_OK
        )

    @allow_permission([ROLE.ADMIN, ROLE.MEMBER], level="WORKSPACE")
    def post(self, request, slug):
        workspace = Workspace.objects.get(slug=slug)
        if not can_see(workspace, request.user):
            return Response(NOT_FOR_YOU, status=status.HTTP_403_FORBIDDEN)
        own = IssueView.objects.filter(
            workspace=workspace, project__isnull=True, atlante_sfera__isnull=False, owned_by=request.user
        )
        if own.count() >= VIEWS_MAX:
            return Response(TOO_MANY, status=status.HTTP_400_BAD_REQUEST)
        try:
            name = clean_name(workspace, request.user, request.data.get("name"))
            # "Solo io" when the request does not say (Rick, 16 and 23 November): shared only when chosen.
            access = clean_access(request.data.get("access", PRIVATE))
            settings = clean_settings(workspace, request.data.get("settings") or {})
            filters = clean_filters(request.data.get("filters"))
        except Refused as refused:
            return Response({"error": str(refused)}, status=status.HTTP_400_BAD_REQUEST)
        with transaction.atomic():
            view = IssueView.objects.create(
                workspace=workspace,
                name=name,
                query={},
                rich_filters=filters,
                access=access,
                owned_by=request.user,
            )
            SferaView.objects.create(view=view, workspace=workspace, settings=settings)
        admin = is_workspace_admin(workspace, request.user)
        return Response(view_row(view, request.user, admin), status=status.HTTP_201_CREATED)


class SferaViewEndpoint(BaseAPIView):
    """PATCH: "Salva" of the bar "Hai cambiato <vista>" and "Modifica". DELETE: "Elimina", after the question. Who
    made the view, or the admin of the workspace for the views they see."""

    def _view(self, request, slug, pk):
        """(workspace, view, None) or (None, None, answer). A view the person does not see does not exist for them."""
        workspace = Workspace.objects.get(slug=slug)
        if not can_see(workspace, request.user):
            return None, None, Response(NOT_FOR_YOU, status=status.HTTP_403_FORBIDDEN)
        view = visible_views(workspace, request.user).select_related("atlante_sfera").filter(pk=pk).first()
        if view is None:
            return None, None, Response(VIEW_NOT_FOUND, status=status.HTTP_404_NOT_FOUND)
        if view.owned_by_id != request.user.id and not is_workspace_admin(workspace, request.user):
            return None, None, Response(NOT_YOURS, status=status.HTTP_403_FORBIDDEN)
        return workspace, view, None

    @allow_permission([ROLE.ADMIN, ROLE.MEMBER], level="WORKSPACE")
    def patch(self, request, slug, pk):
        workspace, view, refused = self._view(request, slug, pk)
        if refused is not None:
            return refused
        try:
            with transaction.atomic():
                # One change at a time: two people saving the same view do not mix their choices.
                view = IssueView.objects.select_for_update().get(pk=view.pk)
                link = SferaView.objects.select_for_update().get(view=view)
                if "name" in request.data:
                    view.name = clean_name(workspace, request.user, request.data.get("name"), but=view)
                if "access" in request.data:
                    access = clean_access(request.data.get("access"))
                    # "Solo io" is of who made the view: an admin does not make somebody else's view disappear.
                    if access != view.access and view.owned_by_id != request.user.id:
                        raise Refused("Chi vede una vista lo cambia solo chi l'ha creata.")
                    view.access = access
                if "filters" in request.data:
                    view.rich_filters = clean_filters(request.data.get("filters"))
                if "settings" in request.data:
                    link.settings = clean_settings(workspace, request.data.get("settings") or {})
                    link.save()
                view.save()
        except Refused as refused_why:
            return Response({"error": str(refused_why)}, status=status.HTTP_400_BAD_REQUEST)
        view = IssueView.objects.select_related("atlante_sfera").get(pk=view.pk)
        return Response(
            view_row(view, request.user, is_workspace_admin(workspace, request.user)), status=status.HTTP_200_OK
        )

    @allow_permission([ROLE.ADMIN, ROLE.MEMBER], level="WORKSPACE")
    def delete(self, request, slug, pk):
        workspace, view, refused = self._view(request, slug, pk)
        if refused is not None:
            return refused
        with transaction.atomic():
            # As Plane does with its views: the row is kept, marked as taken away.
            UserFavorite.objects.filter(
                workspace=workspace, entity_identifier=view.id, project__isnull=True, entity_type="view"
            ).delete()
            view.delete()
            registro.write(workspace, request.user, "vista_eliminata", view.name)
        return Response(status=status.HTTP_204_NO_CONTENT)


class SferaProjectsEndpoint(BaseAPIView):
    """GET ?tipo=&cliente=: the projects a task made from a view can go to. Only the projects where the person can
    make tasks (the team of the project, not a guest) and that respect the filters of the view: with one kind of
    work, the projects of that kind (the ones of its template, or that already have tasks of that kind); with one
    client, its projects and the ones without a client, where the task takes the client itself. With them, for
    each project, the state of every phase: with the + of a column the task is born in that phase."""

    @allow_permission([ROLE.ADMIN, ROLE.MEMBER], level="WORKSPACE")
    def get(self, request, slug):
        workspace = Workspace.objects.get(slug=slug)
        if not can_see(workspace, request.user):
            return Response(NOT_FOR_YOU, status=status.HTTP_403_FORBIDDEN)
        projects = set(
            ProjectMember.objects.filter(
                workspace=workspace,
                member=request.user,
                is_active=True,
                role__gte=ROLE.MEMBER.value,
                project__archived_at__isnull=True,
                project__deleted_at__isnull=True,
            ).values_list("project_id", flat=True)
        )
        kind = request.GET.get("tipo") or None
        if kind is not None:
            if kind not in WORK_TYPES:
                return Response({"error": "Tipo di lavoro: valore non valido."}, status=status.HTTP_400_BAD_REQUEST)
            templates = [template.key for template in TEMPLATES.values() if template.work_type == kind]
            of_kind = set(
                ProjectTemplate.objects.filter(project_id__in=projects, template__in=templates).values_list(
                    "project_id", flat=True
                )
            )
            if not templates:
                # A kind of work without a template of its own (a cover, a carousel): where there is one already.
                of_kind = set(
                    TaskType.objects.filter(kind=kind, issue__project_id__in=projects, issue__deleted_at__isnull=True)
                    .values_list("issue__project_id", flat=True)
                    .distinct()
                )
            projects &= of_kind
        client = request.GET.get("cliente") or None
        if client is not None:
            try:
                client = _uuid(client, "Cliente")
            except Refused as refused:
                return Response({"error": str(refused)}, status=status.HTTP_400_BAD_REQUEST)
            of_clients = dict(ProjectClient.objects.filter(project_id__in=projects).values_list("project_id", "client_id"))
            projects = {project for project in projects if str(of_clients.get(project, client)) == client}
        return Response(
            {
                "project_ids": sorted(str(project) for project in projects),
                # With the + of a column by phase the task is born in that phase: its state in each project.
                "phase_states": phase_targets(projects),
            },
            status=status.HTTP_200_OK,
        )


# The view of the test data ------------------------------------------------------------------------------------------

PRODUZIONE_VIDEO = "Produzione video"
# The columns "Produzione video" opens with (docs/proposta-bacheca-di-reparto.md, check 8): the others are closed in
# the bar on the left, with their numbers.
PRODUZIONE_VIDEO_OPEN = ("da_girare", "girato", "montaggio", "grafica_copertina", "revisione_interna")


def make_produzione_video(workspace, owner):
    """The view "Produzione video" (Tipo di lavoro Video, Colonne Fasi, Righe per Persona, the other phases closed),
    for who sees the Sfera. Made once: (view, True when it was made now)."""
    existing = IssueView.objects.filter(
        workspace=workspace, project__isnull=True, atlante_sfera__isnull=False, name__iexact=PRODUZIONE_VIDEO
    ).first()
    if existing is not None:
        return existing, False
    closed = list(
        dict.fromkeys(
            phase.key
            for template in TEMPLATES.values()
            for phase in template.phases
            if phase.group != "cancelled" and phase.key not in PRODUZIONE_VIDEO_OPEN
        )
    )
    settings = {**DEFAULTS, "columns": "fasi", "rows": "persona", "workType": "video", "closedPhases": closed}
    with transaction.atomic():
        view = IssueView.objects.create(
            workspace=workspace, name=PRODUZIONE_VIDEO, query={}, access=ACCESS[SHARED], owned_by=owner
        )
        SferaView.objects.create(view=view, workspace=workspace, settings=settings)
    return view, True


def give_missing_work_types(workspace):
    """For the test data: the tasks of the projects with a template made before the kinds of work existed get the kind
    of their template, as a task made today does. Returns how many."""
    templates = dict(
        ProjectTemplate.objects.filter(project__workspace=workspace).values_list("project_id", "template")
    )
    without = Issue.issue_objects.filter(workspace=workspace, project_id__in=templates).exclude(
        pk__in=TaskType.objects.filter(issue__workspace=workspace).values("issue_id")
    )
    rows = [
        TaskType(issue_id=issue_id, kind=TEMPLATES[templates[project_id]].work_type)
        for issue_id, project_id in without.values_list("id", "project_id")
        if templates[project_id] in TEMPLATES
    ]
    TaskType.objects.bulk_create(rows)
    return len(rows)


# Plane's own views of the workspace ---------------------------------------------------------------------------------


class AtlanteWorkspaceViewViewSet(WorkspaceViewViewSet):
    """Plane's views of the workspace (Visualizzazioni), without the views of the Sfera: they are listed, opened,
    changed and taken away only from the Sfera, by who sees it. It answers on Plane's own addresses, registered
    before Plane's (override_urls.py); everything else is Plane's."""

    def get_queryset(self):
        return super().get_queryset().filter(atlante_sfera__isnull=True)

    def _of_the_sfera(self, slug, pk):
        return SferaView.objects.filter(view_id=pk, workspace__slug=slug).exists()

    def partial_update(self, request, slug, pk):
        if self._of_the_sfera(slug, pk):
            return Response({"error": "The required object does not exist."}, status=status.HTTP_404_NOT_FOUND)
        # By name: Plane's check of who can do it reads them so.
        return super().partial_update(request, slug=slug, pk=pk)

    def destroy(self, request, slug, pk):
        if self._of_the_sfera(slug, pk):
            return Response({"error": "The required object does not exist."}, status=status.HTTP_404_NOT_FOUND)
        return super().destroy(request, slug=slug, pk=pk)
