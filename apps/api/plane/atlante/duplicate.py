# Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Duplicare task e progetti (compito 03, pezzo 8; request 19; zeta3-progetti, docs/proposta-chiudere-e-duplicare.md,
approved by Rick on 29 October 2026).

A task is duplicated in one click, without a window. The copy is a new task of today:
- it starts from the first phase of the template, with the people of the roles of the project, without dates;
- it takes: the title with "(copia)", the description, the kind of work and the urgency, the section and the labels,
  the files and the links (the same files, not a second copy of them), the sub-tasks (all to do), the responsible;
- it leaves: the phase, the executor and the reviewers, the dates, the comments and the history, the reviews, the
  "Visto" and the rounds of the client, the relations with other tasks.
"Annulla" of the notice takes the copy away from everything, for who made it and for a short time.

A project is duplicated from a small window: name, client, code, and what to copy. The template stays the one of
the project it comes from, with its phases as the admins left them. The tasks done, the comments, the history and
the Richieste in arrivo are never copied.

Who can: today Plane's permissions (who can create tasks in the project, who can create projects in the workspace);
the permissions by profile arrive with the 0.6. The views check them (duplicate_views.py)."""

import json
import re
import uuid

from crum import get_current_user
from django.db import transaction
from django.db.models import Min
from django.utils import timezone

from plane.atlante.intake_box import ensure_intake_box
from plane.atlante.models import (
    Client,
    IssueClient,
    PhaseBinding,
    PhaseEntry,
    PlaneCover,
    ProjectClient,
    ProjectRole,
    ProjectTemplate,
    TaskCopy,
    TaskRole,
    TaskType,
)
from plane.atlante.notices import without_notices
from plane.atlante import registro
from plane.atlante.client_images import project_managers_follow_the_client
from plane.atlante.phases import (
    TEAM_ROLE,
    _state_name,
    born_without_dates,
    enter_phase,
    person_name,
    record_by_person,
    work_type,
)
from plane.atlante.project_account import MISSING as ACCOUNT_MISSING
from plane.atlante.project_account import NOT_TEAM as ACCOUNT_NOT_TEAM
from plane.atlante.project_account import give_account
from plane.atlante.project_names import is_forbidden_name, suggest_code
from plane.atlante.project_templates import RESPONSIBLE, RESPONSIBLE_ROLE, ROLES, TEMPLATES, WORK_TYPES
from plane.db.models import (
    FileAsset,
    Issue,
    IssueActivity,
    IssueComment,
    IssueLabel,
    IssueLink,
    Label,
    Module,
    ModuleIssue,
    Notification,
    Project,
    ProjectIdentifier,
    ProjectMember,
    ProjectUserProperty,
    State,
    WorkspaceMember,
)

COPY_SUFFIX = " (copia)"
NAME_LENGTH = 255
CODE_LENGTH = 12
COVER_KIND = "copertina"
# The most tasks one request makes, counted at every depth (the task, its sub-tasks, theirs): more would be a
# mistake, or somebody trying to keep the server busy (security reviewer, pezzo 8).
MAX_SUB_TASKS = 100
MAX_PROJECT_TASKS = 500
TOO_MANY = "Sono troppe task da copiare insieme: più di {limit}."
CLOSED_GROUPS = ("completed", "cancelled")
ATTACHMENT = FileAsset.EntityTypeContext.ISSUE_ATTACHMENT
DESCRIPTION_FILE = FileAsset.EntityTypeContext.ISSUE_DESCRIPTION
ADMIN = 20


class DuplicateError(Exception):
    """A refusal to show to the person, in Italian. `field` names the field of the window it belongs to."""

    def __init__(self, message, field=None, status=400):
        super().__init__(message)
        self.field = field
        self.status = status


def is_id(value):
    try:
        uuid.UUID(str(value))
    except ValueError:
        return False
    return isinstance(value, str)


def code_of(issue):
    return f"{issue.project.identifier}-{issue.sequence_id}"


def copy_name(name):
    """ "Reel tutorial ricetta (copia)": never longer than Plane allows."""
    return f"{name[: NAME_LENGTH - len(COPY_SUFFIX)].rstrip()}{COPY_SUFFIX}"


def can_create_tasks(project_id, user):
    """Plane's rule for a new task: an active member of the project who is not a guest."""
    return ProjectMember.objects.filter(
        project_id=project_id, member=user, is_active=True, role__gte=TEAM_ROLE, project__archived_at__isnull=True
    ).exists()


def first_state(project):
    """Where a new task of the project starts: the first phase of its template (Plane's default state)."""
    states = State.objects.filter(project=project, is_triage=False).exclude(group="triage")
    return states.filter(default=True).first() or states.order_by("sequence").first()


def kind_of(issue):
    """The kind of work of the task; without one, the one of the template of its project."""
    kind = work_type(issue)
    if kind:
        return kind
    key = ProjectTemplate.objects.filter(project_id=issue.project_id).values_list("template", flat=True).first()
    template = TEMPLATES.get(key)
    return template.work_type if template else None


def kind_name(issue):
    """ "Video", "Post": the kind of work as the list of the other projects names it ("Progetti Video di cui fai
    parte")."""
    return WORK_TYPES.get(kind_of(issue))


def other_projects(issue, user):
    """ "Duplica in un altro progetto": the other projects with the same kind of work where the person can create
    tasks, by name."""
    kind = kind_of(issue)
    keys = [key for key, template in TEMPLATES.items() if template.work_type == kind]
    if not kind or not keys:
        return []
    mine = ProjectMember.objects.filter(
        workspace_id=issue.workspace_id, member=user, is_active=True, role__gte=TEAM_ROLE
    ).values("project_id")
    projects = (
        Project.objects.filter(
            workspace_id=issue.workspace_id,
            archived_at__isnull=True,
            id__in=mine,
            atlante_template__template__in=keys,
        )
        .exclude(pk=issue.project_id)
        .order_by("name")
    )
    clients = {
        link.project_id: link.client
        for link in ProjectClient.objects.filter(project__in=projects).select_related("client")
    }
    return [
        {
            "id": str(project.id),
            "name": project.name,
            "identifier": project.identifier,
            "client_id": str(clients[project.id].id) if project.id in clients else None,
        }
        for project in projects
    ]


# What goes into the copy


def copy_channels(source, copy):
    """The channels of the task, all without a tick. They arrive with the 0.6 (zeta3-progetti,
    docs/proposta-canali.md, control 15): here they will be copied, each one unticked and without its link. Until
    then a task has no channels and nothing is copied."""
    return None


def _copy_files(source, copy, kind):
    """The same files, not a second copy of them: a new row for the copy that points to the file already stored.
    Returns {old asset id: new asset id}."""
    made = {}
    files = FileAsset.objects.filter(issue=source, entity_type=kind, is_uploaded=True, is_deleted=False)
    for asset in files.order_by("created_at"):
        new = FileAsset.objects.create(
            attributes=asset.attributes,
            asset=asset.asset.name,
            size=asset.size,
            workspace_id=copy.workspace_id,
            project_id=copy.project_id,
            issue=copy,
            entity_type=kind,
            entity_identifier=str(copy.id) if asset.entity_identifier else None,
            is_uploaded=True,
            storage_metadata=asset.storage_metadata,
        )
        made[str(asset.id)] = str(new.id)
    return made


def _with_new_files(text, made):
    for old, new in made.items():
        text = text.replace(old, new)
    return text


def _copy_description(source, copy):
    """The images inside the description are files of the task: the copy gets its own rows for them, so it shows
    them also in another project."""
    made = _copy_files(source, copy, DESCRIPTION_FILE)
    if not made:
        return
    copy.description_html = _with_new_files(copy.description_html or "", made)
    copy.description_json = json.loads(_with_new_files(json.dumps(copy.description_json or {}), made))
    copy.save(update_fields=["description_html", "description_json", "description_stripped", "updated_at"])


def _copy_labels(source, copy, labels=None):
    """The labels of the task. In another project: the labels of the workspace, and the ones of that project with
    the same name. `labels`: {old label id: new label id}, when a whole project is copied."""
    rows = IssueLabel.objects.filter(issue=source).select_related("label")
    same_project = source.project_id == copy.project_id
    by_name = None
    for row in rows:
        label = row.label
        if labels is not None and label.id in labels:
            label_id = labels[label.id]
        elif label.project_id is None or same_project:
            label_id = label.id
        else:
            if by_name is None:
                by_name = {
                    name.casefold(): label_id
                    for label_id, name in Label.objects.filter(project_id=copy.project_id).values_list("id", "name")
                }
            label_id = by_name.get(label.name.casefold())
        if label_id:
            IssueLabel.objects.get_or_create(
                issue=copy,
                label_id=label_id,
                defaults={"project_id": copy.project_id, "workspace_id": copy.workspace_id},
            )


def _copy_sections(source, copy, modules=None):
    """The sections ("Sezione", Plane's modules) of the task. In another project: the ones with the same name."""
    rows = ModuleIssue.objects.filter(issue=source).select_related("module")
    same_project = source.project_id == copy.project_id
    by_name = None
    for row in rows:
        if modules is not None and row.module_id in modules:
            module_id = modules[row.module_id]
        elif same_project:
            module_id = row.module_id
        else:
            if by_name is None:
                found = Module.objects.filter(project_id=copy.project_id, archived_at__isnull=True)
                by_name = {name.casefold(): module_id for module_id, name in found.values_list("id", "name")}
            module_id = by_name.get(row.module.name.casefold())
        if module_id:
            ModuleIssue.objects.get_or_create(
                issue=copy,
                module_id=module_id,
                defaults={"project_id": copy.project_id, "workspace_id": copy.workspace_id},
            )


def _copy_links(source, copy):
    for link in IssueLink.objects.filter(issue=source).order_by("created_at"):
        IssueLink.objects.create(
            issue=copy,
            project_id=copy.project_id,
            workspace_id=copy.workspace_id,
            title=link.title,
            url=link.url,
            metadata=link.metadata,
        )


def _copy_responsible(source, copy):
    """The responsible chosen on the task, if in the project of the copy they are of the team; otherwise the
    Account of that project, as for every task."""
    chosen = TaskRole.objects.filter(issue=source, role=RESPONSIBLE).values_list("member_id", flat=True).first()
    if chosen and ProjectMember.objects.filter(
        project_id=copy.project_id, member_id=chosen, is_active=True, role__gte=TEAM_ROLE
    ).exists():
        TaskRole.objects.create(issue=copy, role=RESPONSIBLE, member_id=chosen)


def _to_the_top(copy):
    """On top of its column, also where the order of the board is the one made by hand."""
    lowest = Issue.objects.filter(project_id=copy.project_id, state_id=copy.state_id).aggregate(low=Min("sort_order"))
    if lowest["low"] is not None:
        copy.sort_order = lowest["low"] - 10000
        Issue.objects.filter(pk=copy.pk).update(sort_order=copy.sort_order)


def _born(copy, user):
    """The first line of the history of a task, as Plane writes it for every new task."""
    IssueActivity.objects.create(
        issue=copy,
        project_id=copy.project_id,
        workspace_id=copy.workspace_id,
        comment="created the issue",
        verb="created",
        actor=user,
        epoch=int(timezone.now().timestamp()),
    )


def _sub_tasks(source, only_open=False):
    children = Issue.issue_objects.filter(parent=source).order_by("sequence_id")
    if only_open:
        children = children.exclude(state__group__in=CLOSED_GROUPS)
    return list(children.select_related("project", "state")[: MAX_SUB_TASKS + 1])


class Budget:
    """How many tasks a request may still make."""

    def __init__(self, limit):
        self.limit, self.left = limit, limit

    def take(self):
        self.left -= 1
        if self.left < 0:
            raise DuplicateError(TOO_MANY.format(limit=self.limit))


def _cover_state(project_id):
    """The phase where a cover is born in the project, if its template has one."""
    key = ProjectTemplate.objects.filter(project_id=project_id).values_list("template", flat=True).first()
    template = TEMPLATES.get(key)
    if template is None or not template.cover_phase:
        return None
    return State.objects.filter(
        pk__in=PhaseBinding.objects.filter(project_id=project_id, phase=template.cover_phase).values("state_id")
    ).first()


def copy_task(
    source,
    user,
    project=None,
    *,
    suffix=True,
    parent=None,
    parent_copy=None,
    labels=None,
    modules=None,
    only_open_sub_tasks=False,
    state=None,
    budget=None,
    undoable=True,
):
    """The copy of `source`, made by `user`, in `project` (the same project when None). Returns the new task.
    Inside a transaction of the caller. `budget`: how many tasks the whole request may make. `undoable`: False for the
    tasks of a duplicated project, which are not copies to take away one by one ("Annulla la copia" is of "Duplica")."""
    budget = budget or Budget(MAX_SUB_TASKS + 1)
    budget.take()
    target = project or source.project
    state = state or first_state(target)
    if state is None:
        raise DuplicateError("Il progetto non ha fasi: non si può creare la copia.")
    same_project = target.id == source.project_id
    kind = work_type(source)
    copy = Issue.objects.create(
        project=target,
        workspace_id=target.workspace_id,
        name=copy_name(source.name) if suffix else source.name,
        state=state,
        priority=source.priority,
        description_html=source.description_html,
        description_json=source.description_json,
        parent=parent,
        type_id=source.type_id if same_project else None,
    )
    row = TaskCopy.objects.create(
        issue=copy, source=source, parent_copy=parent_copy, used_at=None if undoable else timezone.now()
    )
    if kind:
        TaskType.objects.create(issue=copy, kind=kind)
    own_client = IssueClient.objects.filter(issue=source).first()
    if own_client is not None and same_project:
        IssueClient.objects.create(
            issue=copy, client_id=own_client.client_id, project_id=target.id, workspace_id=target.workspace_id
        )
    _copy_responsible(source, copy)
    _copy_labels(source, copy, labels)
    _copy_sections(source, copy, modules)
    _copy_links(source, copy)
    _copy_files(source, copy, ATTACHMENT)
    _copy_description(source, copy)
    copy_channels(source, copy)
    _born(copy, user)
    # Only the code of the task: in another project its guests must not read the name of the project it comes from.
    record_by_person(
        copy,
        user,
        f"ha duplicato {code_of(source)}: la copia riparte dalla fase {state.name}, senza date. "
        "Commenti e Storico non si copiano.",
    )
    # The rule of the first phase: the people of the roles of the project. No delivery: the dates are not copied.
    with born_without_dates():
        enter_phase(copy, created=True)
    # The sub-tasks, all to do. A video gets its cover from the rule, as every new video: the old cover is not
    # copied a second time.
    # What the rule made (the cover) is written down as made with the copy: "Annulla" takes away only what is
    # written down, never a task somebody put under the copy later.
    born = list(Issue.objects.filter(parent=copy))
    TaskCopy.objects.bulk_create([TaskCopy(issue=cover, source=None, parent_copy=row) for cover in born])
    has_new_cover = TaskType.objects.filter(issue__in=born, kind=COVER_KIND).exists()
    children = _sub_tasks(source, only_open=only_open_sub_tasks)
    if len(children) > MAX_SUB_TASKS:
        raise DuplicateError(TOO_MANY.format(limit=MAX_SUB_TASKS))
    cover_state = None
    for child in children:
        is_cover = work_type(child) == COVER_KIND
        if is_cover and has_new_cover:
            continue
        if is_cover and cover_state is None:
            cover_state = _cover_state(target.id)
        copy_task(
            child,
            user,
            target,
            suffix=False,
            parent=copy,
            parent_copy=row,
            labels=labels,
            modules=modules,
            only_open_sub_tasks=only_open_sub_tasks,
            state=cover_state if is_cover else None,
            budget=budget,
            undoable=undoable,
        )
    return copy


def duplicate_task(source, user, project=None):
    """ "Duplica" and "Duplica in un altro progetto": the copy and what the notice says."""
    target = project or source.project
    with transaction.atomic():
        copy = copy_task(source, user, target)
        _to_the_top(copy)
    copy = Issue.issue_objects.select_related("project", "state").get(pk=copy.pk)
    return copy


def copy_payload(copy, source):
    return {
        "id": str(copy.id),
        "project_id": str(copy.project_id),
        "state_id": str(copy.state_id),
        "code": code_of(copy),
        "name": copy.name,
        "phase": copy.state.name,
        # Another project: the notice names it ("Copia creata in Delta Vini · Video: DLTV-17").
        "project_name": copy.project.name if copy.project_id != source.project_id else None,
        "sub_tasks": [
            str(child_id) for child_id in Issue.issue_objects.filter(parent=copy).values_list("id", flat=True)
        ],
    }


# "Annulla"


USED = "Sulla copia qualcuno ha già lavorato: adesso è una task come le altre."


def _root(row):
    """The copy a row belongs to: itself, or the copy its sub-task was made with."""
    while row is not None and row.parent_copy_id is not None:
        row = row.parent_copy
    return row


def mark_used(issue_id, others_only=False):
    """Somebody has worked on a copy, or on a sub-task made with it: from now on "Annulla la copia" is not in its
    menu and the server refuses it. A comment and a move to another phase count whoever makes them. With
    `others_only`, a change counts only when a person other than who made the copy makes it (the title, the
    description, the dates, the people, a file, a link): who made the copy can still give it its title and take it
    away, but never the work of somebody else (there is no limit of time any more: Rick, 15 November). The rules
    of Atlante, which are nobody, do not count. Called from the signals; one small query for a task that is not a
    copy."""
    row = TaskCopy.objects.filter(issue_id=issue_id).select_related("parent_copy").first()
    root = _root(row)
    if root is None or root.used_at is not None:
        return
    if others_only:
        person = get_current_user()
        if person is None or person.is_anonymous or getattr(person, "is_bot", False):
            return
        if person.id == root.created_by_id:
            return
    TaskCopy.objects.filter(pk=root.pk, used_at__isnull=True).update(used_at=timezone.now())


def can_undo(copy, user):
    """Whether "Annulla la copia" is in the menu of the task for this person: a copy made by them with Duplica, that
    nobody has worked on as far as the register knows. The whole check is made again when they press it."""
    return TaskCopy.objects.filter(
        issue=copy, parent_copy__isnull=True, created_by=user, used_at__isnull=True
    ).exists()


def undo_copy(copy, user):
    """ "Annulla" of the notice and "Annulla la copia" of the menu of the copy (Rick, 15 November: no limit of
    time): the copy goes away from the board, from the Home of everybody and from the notices, with the sub-tasks
    made with it and the cover of the rule. Only who made it, and only while nobody has worked on it: after that it
    is a task like the others."""
    with transaction.atomic():
        # Checked and taken away in one go, with the row of the copy held: a comment saved at the same moment either
        # comes first, and the copy stays, or finds the copy already gone.
        row = TaskCopy.objects.select_for_update().filter(issue=copy).first()
        if row is None or row.parent_copy_id is not None:
            raise DuplicateError("Questa task non è una copia fatta con Duplica.")
        if row.created_by_id != user.id:
            raise DuplicateError("La copia la può annullare solo chi l'ha fatta.", status=403)
        if row.used_at is not None:
            raise DuplicateError(USED)
        made = [copy.id, *_made_with(row)]
        if not _untouched(copy, made, row.created_by_id):
            used = True
        else:
            used = False
            Notification.objects.filter(entity_identifier__in=made, entity_name="issue").delete()
            # As Plane's "Elimina" of a task: marked as deleted, nothing is erased from the database.
            for issue in Issue.objects.filter(id__in=made).order_by("-created_at"):
                issue.delete()
            # Who undid it, in the register and in the Storico of the task it came from (security reviewer, fine
            # 0.5, point 7).
            code = f"{copy.project.identifier}-{copy.sequence_id}"
            source = Issue.issue_objects.filter(pk=row.source_id).first()
            if source is not None:
                record_by_person(source, user, f"ha annullato la copia {code}, fatta con Duplica.")
            registro.write(copy.workspace, user, "copia_annullata", f"{code} {copy.name}", copy.project)
    if used:
        # Written down (outside the transaction above, which the refusal does not undo), so that the menu of the
        # copy stops offering it.
        TaskCopy.objects.filter(pk=row.pk, used_at__isnull=True).update(used_at=timezone.now())
        raise DuplicateError(USED)
    return [str(issue_id) for issue_id in made]


def _untouched(copy, made, maker_id):
    """Nobody has worked on the copy or on what was made with it. A comment, a move to another phase, a sub-task
    put under it or taken away from it (also a task of somebody else put under the copy: it is not ours to take
    away) count whoever did them. Anything a person other than who made the copy did counts too, also when it does
    not pass through the save of the task (security reviewer, giro 2): a line they wrote in the history of the
    task (the dates moved on a calendar, a section, a relation). The choices of the sheet are written down at
    once by their own address (mark_used in phase_views)."""
    tasks = {task.id: task for task in Issue.issue_objects.filter(id__in=made)}
    if len(tasks) != len(made):
        return False
    if IssueComment.objects.filter(issue_id__in=made).exists():
        return False
    if any(PhaseEntry.objects.filter(issue_id=task_id).count() > 1 for task_id in made):
        return False
    if Issue.issue_objects.filter(parent_id__in=made).exclude(id__in=made).exists():
        return False
    if any(task.parent_id not in tasks for task_id, task in tasks.items() if task_id != copy.id):
        return False
    written = IssueActivity.objects.filter(issue_id__in=made, actor__isnull=False, actor__is_bot=False)
    return not written.exclude(actor_id=maker_id).exists()


def _made_with(row):
    """The tasks written down as made with a copy, at every depth: its sub-tasks copied and the cover of the rule.
    Nothing else: a task put under the copy by hand is not in the list."""
    ids = []
    for child in TaskCopy.objects.filter(parent_copy=row):
        ids.append(child.issue_id)
        ids.extend(_made_with(child))
    return ids


# A whole project


def can_create_projects(workspace_id, user):
    """Plane's rule for a new project: an admin or a member of the workspace, not a guest."""
    return WorkspaceMember.objects.filter(
        workspace_id=workspace_id, member=user, is_active=True, role__gte=TEAM_ROLE
    ).exists()


def _open_tasks(project):
    return (
        Issue.issue_objects.filter(project=project)
        .exclude(state__group__in=(*CLOSED_GROUPS, "triage"))
        .select_related("project", "state")
    )


def _team(project):
    """The people of the project who are of the team (not the guests, never copied: a guest is somebody of one
    client) and still active in the workspace."""
    active = WorkspaceMember.objects.filter(
        workspace_id=project.workspace_id, is_active=True, role__gte=TEAM_ROLE
    ).values("member_id")
    return ProjectMember.objects.filter(
        project=project, is_active=True, role__gte=TEAM_ROLE, member_id__in=active, member__is_bot=False
    )


def _roles(project):
    members = set(_team(project).values_list("member_id", flat=True))
    roles = ProjectRole.objects.filter(project=project).select_related("member").order_by("created_at")
    return [role for role in roles if role.member_id in members]


def project_form(project, user):
    """What the window "Duplica progetto" shows before anything is made."""
    key = ProjectTemplate.objects.filter(project=project).values_list("template", flat=True).first()
    template = TEMPLATES.get(key)
    name = copy_name(project.name)
    client = ProjectClient.objects.filter(project=project).select_related("client").first()
    roles = _roles(project)
    people = {}
    for role in roles:
        people.setdefault(role.role, []).append(role.member.first_name or person_name(role.member))
    return {
        "source": {"id": str(project.id), "name": project.name},
        "template": template.name if template else None,
        "name": name,
        "client_id": str(client.client_id) if client else None,
        "code": suggest_code(project.workspace_id, name),
        "has_account": RESPONSIBLE_ROLE in people,
        "roles": [
            {"role": role, "name": ROLES.get(role, role), "people": names}
            for role, names in people.items()
        ],
        "sections": Module.objects.filter(project=project, archived_at__isnull=True).count(),
        "labels": Label.objects.filter(project=project).count(),
        "open_tasks": _open_tasks(project).count(),
    }


def _clean_code(value):
    return value.strip().upper() if isinstance(value, str) else ""


def check_project_copy(source, data):
    """The choices of the window, checked: (clean values, {field: error in Italian})."""
    errors = {}
    workspace_id = source.workspace_id
    name = data.get("nome").strip() if isinstance(data.get("nome"), str) else ""
    if not name:
        errors["nome"] = "Scrivi il nome del progetto."
    elif len(name) > NAME_LENGTH:
        errors["nome"] = f"Il nome è troppo lungo: al massimo {NAME_LENGTH} caratteri."
    elif is_forbidden_name(name):
        errors["nome"] = "Il nome non può contenere < e >, né cominciare con = + - @."
    elif Project.objects.filter(workspace_id=workspace_id, name=name).exists():
        errors["nome"] = "C'è già un progetto con questo nome."
    code = _clean_code(data.get("codice"))
    if not code:
        errors["codice"] = "Scrivi il codice del progetto."
    elif len(code) > CODE_LENGTH:
        errors["codice"] = f"Il codice è troppo lungo: al massimo {CODE_LENGTH} caratteri."
    elif not re.fullmatch(r"[A-Z0-9]+", code):
        errors["codice"] = "Nel codice vanno solo lettere e numeri, senza spazi."
    elif (
        Project.objects.filter(workspace_id=workspace_id, identifier=code).exists()
        or ProjectIdentifier.objects.filter(workspace_id=workspace_id, name=code).exists()
    ):
        errors["codice"] = "Questo codice è già di un altro progetto: deve essere unico."
    client_id = data.get("cliente") or None
    if client_id is not None:
        known = is_id(client_id) and Client.objects.filter(workspace_id=workspace_id, pk=client_id).exists()
        if not known:
            errors["cliente"] = "Cliente non trovato."
    choices = {}
    for key in ("ruoli", "sezioni", "etichette", "task"):
        value = data.get(key)
        choices[key] = value if isinstance(value, bool) else key != "task"
    account = None
    needs_account = not choices["ruoli"] or not any(role.role == RESPONSIBLE_ROLE for role in _roles(source))
    if needs_account:
        account = data.get("account") or None
        if account is None:
            errors["account"] = ACCOUNT_MISSING
        elif not (
            is_id(account)
            and WorkspaceMember.objects.filter(
                workspace_id=workspace_id, member_id=account, is_active=True, role__gte=TEAM_ROLE
            ).exists()
        ):
            errors["account"] = ACCOUNT_NOT_TEAM
    if choices["task"] and not errors and _open_tasks(source).count() > MAX_PROJECT_TASKS:
        errors["task"] = (
            f"Il progetto ha più di {MAX_PROJECT_TASKS} task aperte: sono troppe per copiarle insieme."
        )
    return {"name": name, "code": code, "client_id": client_id, "account": account, **choices}, errors


PROJECT_FIELDS = (
    "description",
    "description_text",
    "description_html",
    "network",
    "emoji",
    "icon_prop",
    "module_view",
    "cycle_view",
    "issue_views_view",
    "page_view",
    "intake_view",
    "is_time_tracking_enabled",
    "is_issue_type_enabled",
    "guest_view_all_features",
    "archive_in",
    "close_in",
    "logo_props",
    "timezone",
)


def _copy_states(source, project):
    """The same phases and the same rules: the states as the admins left them (names, colors, order) and their
    links to the phases of the template. Returns {old state id: new state}."""
    states = {}
    for state in State.objects.filter(project=source, is_triage=False).exclude(group="triage").order_by("sequence"):
        new = State.objects.create(
            project=project,
            workspace_id=project.workspace_id,
            name=state.name,
            description=state.description,
            color=state.color,
            group=state.group,
            default=state.default,
        )
        # The order of the source; save() would put every new state at the end.
        State.objects.filter(pk=new.pk).update(sequence=state.sequence)
        states[state.id] = new
    template = ProjectTemplate.objects.filter(project=source).first()
    if template is not None:
        ProjectTemplate.objects.create(project=project, template=template.template)
        for binding in PhaseBinding.objects.filter(project=source, state_id__in=states):
            PhaseBinding.objects.create(
                state=states[binding.state_id], project=project, template=binding.template, phase=binding.phase
            )
    if source.default_state_id in states:
        Project.objects.filter(pk=project.pk).update(default_state=states[source.default_state_id])
    return states


def _copy_people(source, project, user):
    """Ruoli e persone: the team of the project with the same roles. Who duplicates is an admin of the new project,
    as who creates one."""
    for member in _team(source).exclude(member=user):
        ProjectMember.objects.create(
            project=project, member_id=member.member_id, role=member.role, workspace_id=project.workspace_id
        )
    for role in _roles(source):
        ProjectRole.objects.get_or_create(project=project, role=role.role, member_id=role.member_id)


def _copy_project_sections(source, project):
    modules = {}
    members = set(ProjectMember.objects.filter(project=project, is_active=True).values_list("member_id", flat=True))
    for module in Module.objects.filter(project=source, archived_at__isnull=True).order_by("sort_order"):
        new = Module.objects.create(
            project=project,
            workspace_id=project.workspace_id,
            name=module.name,
            description=module.description,
            description_text=module.description_text,
            description_html=module.description_html,
            lead_id=module.lead_id if module.lead_id in members else None,
            sort_order=module.sort_order,
            logo_props=module.logo_props,
        )
        modules[module.id] = new.id
    return modules


def _copy_project_labels(source, project):
    labels, rows = {}, list(Label.objects.filter(project=source).order_by("sort_order"))
    for label in rows:
        new = Label.objects.create(
            project=project,
            workspace_id=project.workspace_id,
            name=label.name,
            description=label.description,
            color=label.color,
            sort_order=label.sort_order,
        )
        labels[label.id] = new.id
    for label in rows:
        if label.parent_id in labels:
            Label.objects.filter(pk=labels[label.id]).update(parent_id=labels[label.parent_id])
    return labels


def _copy_image(source, project):
    """The image of the project: the same one, and whether it is one Plane put at random (the list of projects
    then shows the logo of the client instead)."""
    asset_id = None
    old = source.cover_image_asset
    if old is not None and old.is_uploaded and not old.is_deleted:
        # A row of its own for the same file: who changes the image of one project does not take it from the other.
        asset_id = FileAsset.objects.create(
            attributes=old.attributes,
            asset=old.asset.name,
            size=old.size,
            workspace_id=project.workspace_id,
            project_id=project.id,
            entity_type=old.entity_type,
            is_uploaded=True,
            storage_metadata=old.storage_metadata,
        ).id
    Project.objects.filter(pk=project.pk).update(cover_image=source.cover_image, cover_image_asset_id=asset_id)
    random_photo = PlaneCover.objects.filter(project=source).first()
    if random_photo is not None and random_photo.matches(source):
        PlaneCover.objects.create(project=project, cover_image=random_photo.cover_image, cover_image_asset_id=asset_id)


def _open_on_the_board(source, project):
    """The new project opens on its board for everybody in it, as the proposal says ("si apre la bacheca del progetto
    nuovo"): Plane would open a new project on its list (prova del 15 novembre, segnalazione 3). What each person
    chose to see in the project it comes from (order, properties) is kept."""
    theirs = {row.user_id: row for row in ProjectUserProperty.objects.filter(project=source)}
    for row in ProjectUserProperty.objects.filter(project=project):
        old = theirs.get(row.user_id)
        if old is not None:
            row.display_filters = {**row.display_filters, **(old.display_filters or {})}
            row.display_properties = old.display_properties or row.display_properties
        row.display_filters = {**row.display_filters, "layout": "kanban", "group_by": "state"}
        row.save(update_fields=["display_filters", "display_properties", "updated_at"])


def duplicate_project(source, user, choices):
    """The new project, from the choices of the window already checked (check_project_copy). Returns
    (project, how many tasks were copied)."""
    with transaction.atomic(), without_notices():
        project = Project.objects.create(
            workspace_id=source.workspace_id,
            name=choices["name"],
            identifier=choices["code"],
            **{field: getattr(source, field) for field in PROJECT_FIELDS},
        )
        ProjectIdentifier.objects.create(name=project.identifier, project=project, workspace_id=project.workspace_id)
        ProjectMember.objects.create(project=project, member=user, role=ADMIN, workspace_id=project.workspace_id)
        _copy_states(source, project)
        if choices["ruoli"]:
            _copy_people(source, project, user)
        if choices["account"]:
            give_account(project, choices["account"])
        if choices["client_id"]:
            ProjectClient.objects.create(
                project=project, client_id=choices["client_id"], workspace_id=project.workspace_id
            )
            # For another client the project managers of the copy do not follow by themselves (second security
            # review): who is not an admin gets no logo of the new client this way.
            project_managers_follow_the_client(project, user)
        modules = _copy_project_sections(source, project) if choices["sezioni"] else {}
        labels = {}
        if choices["etichette"]:
            labels = _copy_project_labels(source, project)
            _copy_image(source, project)
        ensure_intake_box(project)
        _open_on_the_board(source, project)
        copied = 0
        if choices["task"]:
            project.refresh_from_db()
            opened = list(_open_tasks(source).order_by("sequence_id"))
            open_ids = {task.id for task in opened}
            budget = Budget(MAX_PROJECT_TASKS)
            for task in opened:
                # A sub-task goes with its parent; alone when its parent is done or cancelled.
                if task.parent_id in open_ids:
                    continue
                if work_type(task) == COVER_KIND and task.parent_id is not None:
                    continue  # the cover of a video already done: a video makes its own
                copy_task(
                    task,
                    user,
                    project,
                    suffix=False,
                    labels=labels,
                    modules=modules,
                    only_open_sub_tasks=True,
                    budget=budget,
                    undoable=False,
                )
            copied = Issue.issue_objects.filter(project=project).count()
    return Project.objects.get(pk=project.pk), copied
