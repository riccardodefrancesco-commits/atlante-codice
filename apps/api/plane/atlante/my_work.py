# Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""The work of each person (compito 03, pezzo 2; the rules are in design-system/sorgenti/regole_home.py of
zeta3-progetti): who executes, who follows the clients and who coordinates; the tasks where a person has a part
(it is their turn, to look at as reviewer, on the way, done); the rows, the days and the sentence of the Home and
of Il tuo lavoro. Built once: the Calendar and the Board of pieces 3 and 4 read the same rows."""

from collections import Counter, defaultdict
from datetime import datetime, time, timedelta

from crum import get_current_user
from django.db.models import Q

from plane.atlante.models import (
    Client,
    ClientApproval,
    InternalReview,
    IssueClient,
    PartDone,
    PhaseBinding,
    ProjectClient,
    ProjectRole,
    ReviewSeen,
    TaskDate,
    TaskRole,
    TaskType,
)
from plane.atlante.phases import MONTHS, ROME
from plane.atlante.approvals import included_rounds
from plane.atlante.reviews import round_name, task_reviewers
from plane.atlante.project_templates import FIXER, RESPONSIBLE, RESPONSIBLE_ROLE, TEMPLATES, URGENCY, WORK_TYPES
from plane.atlante.services import visible_project_filter
from plane.atlante.working_days import add_working_days
from plane.db.models import Issue, IssueAssignee, IssueLabel, State, User, WorkspaceMember

EXECUTES, FOLLOWS, COORDINATES = "esegue", "segue", "coordina"
PROJECT_MANAGER = "project_manager"
ADMIN = 20
CLOSED_GROUPS = ("completed", "cancelled")
WEEKDAYS = ("lunedì", "martedì", "mercoledì", "giovedì", "venerdì", "sabato", "domenica")
SHORT_DAYS = ("lun", "mar", "mer", "gio", "ven", "sab", "dom")
# Urgente, Prioritario, Standard, In blocco, then without urgency (regole_home: "Dentro ogni gruppo").
PRIORITY_ORDER = {"urgent": 0, "high": 1, "medium": 2, "low": 3, "none": 4}
# "manca l'editor": the role of a phase with nobody, with its article.
ROLE_WITH_ARTICLE = {
    "account": "l'account",
    "social_media_manager": "il social media manager",
    "lead_videomaker": "il lead videomaker",
    "videomaker": "il videomaker",
    "editor": "l'editor",
    "grafico": "il grafico",
    "copy": "il copy",
    "revisore_interno": "il revisore",
    "project_manager": "il project manager",
    "sviluppatore": "lo sviluppatore",
    RESPONSIBLE: "il responsabile",
    FIXER: "chi corregge",
}
# "Chi è libero": the work a person does, from their roles in the projects.
ROLE_WORK = {
    "account": "segue i clienti",
    "social_media_manager": "social",
    "lead_videomaker": "riprese",
    "videomaker": "riprese",
    "editor": "montaggio",
    "grafico": "grafica",
    "copy": "testi",
    "revisore_interno": "revisione",
    "project_manager": "coordina",
    "sviluppatore": "siti",
}
TEAM_ROLE = 15
SHOOTING_PHASE = "da_girare"


# Days


def shown_monday(day):
    """The Monday of "questa settimana": this week's, the next one on Saturday and Sunday. One rule for the Home, Il
    tuo lavoro and the Sfera (shownMonday in apps/web/atlante/calendar.ts)."""
    monday = day - timedelta(days=day.weekday())
    return monday + timedelta(days=7) if day.weekday() >= 5 else monday


def week_days(day):
    """Monday to Friday of the week the Home shows: this week, the next one on Saturday and Sunday."""
    monday = shown_monday(day)
    return [monday + timedelta(days=offset) for offset in range(5)]


def next_working_day(day):
    return add_working_days(day, 1)


def previous_working_day(day):
    return add_working_days(day, -1)


def day_name(day, short=False):
    return (SHORT_DAYS if short else WEEKDAYS)[day.weekday()]


def day_label(day):
    """ "martedì 27"."""
    return f"{day_name(day)} {day.day}"


def long_date(day):
    """ "martedì 27 ottobre"."""
    return f"{day_name(day)} {day.day} {MONTHS[day.month - 1]}"


def days_text(days):
    """ "lunedì 2 e martedì 3"; more than two: "lunedì 2, martedì 3 e altri"."""
    labels = [day_label(day) for day in days]
    if len(labels) <= 2:
        return " e ".join(labels)
    return f"{labels[0]}, {labels[1]} e altri"


def short_days_text(days):
    """ "mer e gio"; one day by its whole name: "giovedì"."""
    if len(days) == 1:
        return day_name(days[0])
    names = [day_name(day, short=True) for day in days]
    return ", ".join(names[:-1]) + f" e {names[-1]}"


def when_text(moment, day):
    """ "oggi alle 9:12", "ieri alle 17:40", otherwise "lunedì 26 alle 10:05"."""
    local = moment.astimezone(ROME)
    clock = f"{local.hour}:{local.minute:02d}"
    if local.date() == day:
        return f"oggi alle {clock}"
    if local.date() == day - timedelta(days=1):
        return f"ieri alle {clock}"
    return f"{day_label(local.date())} alle {clock}"


def start_of(day):
    return datetime.combine(day, time.min, tzinfo=ROME)


def plural(count, one, many):
    return f"{count} {one if count == 1 else many}"


# Who is who


def team_people(workspace):
    """The active members of the workspace who work in the team: never guests, never the automation."""
    return WorkspaceMember.objects.filter(
        workspace=workspace, is_active=True, role__gte=TEAM_ROLE, member__is_bot=False, member__is_active=True
    ).select_related("member")


def project_roles(workspace, user):
    return set(
        ProjectRole.objects.of_members()
        .filter(
            project__workspace=workspace,
            project__deleted_at__isnull=True,
            project__archived_at__isnull=True,
            member=user,
        ).values_list("role", flat=True)
    )


def person_kind(workspace, user):
    """Who coordinates is a workspace admin or a project manager in at least one project (28 October); who
    follows the clients is the responsible person (Account) of at least one project; everybody else executes."""
    roles = project_roles(workspace, user)
    admin = WorkspaceMember.objects.filter(workspace=workspace, member=user, is_active=True, role=ADMIN).exists()
    if admin or PROJECT_MANAGER in roles:
        return COORDINATES
    return FOLLOWS if RESPONSIBLE_ROLE in roles else EXECUTES


def followed_projects(workspace, user):
    """The projects the person is the Account of."""
    return set(
        ProjectRole.objects.of_members()
        .filter(
            project__workspace=workspace,
            project__deleted_at__isnull=True,
            project__archived_at__isnull=True,
            role=RESPONSIBLE_ROLE,
            member=user,
        ).values_list("project_id", flat=True)
    )


# Tasks


def visible_tasks(workspace, user):
    return Issue.issue_objects.filter(workspace=workspace).filter(visible_project_filter(workspace, user))


def open_tasks(queryset):
    return queryset.exclude(state__group__in=(*CLOSED_GROUPS, "triage"))


def executed_by(queryset, user_id):
    """The tasks where the person is the executor of the current phase."""
    return queryset.filter(issue_assignee__assignee_id=user_id, issue_assignee__deleted_at__isnull=True).distinct()


def to_look_at(workspace, user):
    """Tasks in Revisione interna where the person is a reviewer and has not marked "Visto" yet (28 October)."""
    reviews = InternalReview.objects.filter(
        closed_at__isnull=True, issue__workspace=workspace, issue__deleted_at__isnull=True
    ).select_related("issue")
    seen = set(ReviewSeen.objects.filter(review__in=reviews, reviewer=user).values_list("review_id", flat=True))
    visible = set(open_tasks(visible_tasks(workspace, user)).values_list("id", flat=True))
    ids = []
    for review in reviews:
        if review.id in seen or review.issue_id not in visible or review.issue.state_id != review.state_id:
            continue
        if str(user.id) in task_reviewers(review.issue):
            ids.append(review.issue_id)
    return ids


def bindings_of(state_ids):
    """{state id: (template, phase)} for the states of template phases."""
    result = {}
    for binding in PhaseBinding.objects.filter(state_id__in=state_ids):
        template = TEMPLATES.get(binding.template)
        phase = template.phase(binding.phase) if template else None
        if phase is not None:
            result[binding.state_id] = (template, phase)
    return result


def is_cover(issue, template):
    return bool(template and template.cover_phase and issue.parent_id)


class Roles:
    """Who has each role on the tasks and in the projects of a set of tasks, loaded once."""

    def __init__(self, issues):
        ids = [issue.id for issue in issues]
        self.task = defaultdict(list)
        for issue_id, role, member_id in (
            TaskRole.objects.filter(issue_id__in=ids)
            .order_by("created_at")
            .values_list("issue_id", "role", "member_id")
        ):
            self.task[(issue_id, role)].append(str(member_id))
        self.project = defaultdict(list)
        for project_id, role, member_id in (
            ProjectRole.objects.filter(project_id__in={issue.project_id for issue in issues})
            .order_by("created_at")
            .values_list("project_id", "role", "member_id")
        ):
            self.project[(project_id, role)].append(str(member_id))

    def people(self, issue, role):
        if role == RESPONSIBLE:
            chosen = self.task.get((issue.id, RESPONSIBLE)) or self.project.get((issue.project_id, RESPONSIBLE_ROLE))
            return (chosen or [])[:1]
        return self.task.get((issue.id, role)) or self.project.get((issue.project_id, role), [])


def coming_to(issue, user_id, bindings, roles, kinds=None):
    """The task is still someone else's, but a later phase of its path is the person's: their role on the task
    or in the project. The cover phase only for covers; in "Revisione interna" corrects who did the work. A cover
    ends with the client's approval and goes to Fatto: the phases after it are not on its path, so it never comes
    to who publishes the video (rules reviewer, 9 November, point 6). A cover is a task of the kind "copertina",
    in whatever model its project has (`kinds`: issue id -> kind): approvals._target_state closes it the same way
    (test of 10 November, BTMS-5: the cover of a video in a project with the model of the posts)."""
    template, phase = bindings.get(issue.state_id, (None, None))
    if template is None:
        return False
    keys = [step.key for step in template.phases]
    cover = is_cover(issue, template) or (kinds or {}).get(issue.id) == "copertina"
    # A cover already at the client (Approvazione cliente) has nothing after it on its path: the client's OK
    # closes it (rules reviewer, fine 0.5, point 1).
    if cover and phase.back:
        return False
    for step in template.phases[keys.index(phase.key) + 1 :]:
        if step.group in CLOSED_GROUPS or not step.executor or step.executor == FIXER:
            continue
        if step.key == template.cover_phase and not cover:
            continue
        if user_id in roles.people(issue, step.executor) or (step.also and user_id in roles.people(issue, step.also)):
            return True
        if cover and step.back:
            break
    return False


# Rows


def short_project_name(project_name, client):
    """ "Alfa Biscotti: video" with its client becomes "video": the row already says the client."""
    if client:
        for separator in (" · ", ": ", " - ", " "):
            prefix = f"{client.name}{separator}"
            if project_name.lower().startswith(prefix.lower()) and len(project_name) > len(prefix):
                rest = project_name[len(prefix) :]
                return rest[:1].upper() + rest[1:]
    return project_name


class Rows:
    """The rows of a set of tasks, with what they need loaded once: phases, clients, executors, dates and the
    notes of reviews and approvals."""

    def __init__(self, issues, user, day):
        self.issues = list(issues.select_related("project", "state"))
        self.user, self.day = user, day
        ids = [issue.id for issue in self.issues]
        self.bindings = bindings_of({issue.state_id for issue in self.issues})
        self.executors = defaultdict(list)
        for issue_id, member_id in (
            IssueAssignee.objects.filter(issue_id__in=ids).order_by("created_at").values_list("issue_id", "assignee_id")
        ):
            self.executors[issue_id].append(str(member_id))
        own = dict(IssueClient.objects.filter(issue_id__in=ids).values_list("issue_id", "client_id"))
        of_project = dict(
            ProjectClient.objects.filter(project_id__in={issue.project_id for issue in self.issues}).values_list(
                "project_id", "client_id"
            )
        )
        client_ids = set(own.values()) | set(of_project.values())
        clients = {client.id: client for client in Client.objects.filter(id__in=client_ids)}
        self.client_of = {
            issue.id: clients.get(own.get(issue.id) or of_project.get(issue.project_id)) for issue in self.issues
        }
        self.published = dict(
            TaskDate.objects.filter(issue_id__in=ids, kind="pubblicazione").values_list("issue_id", "day")
        )
        self.work_type = dict(TaskType.objects.filter(issue_id__in=ids).values_list("issue_id", "kind"))
        self.labels = defaultdict(list)
        for issue_id, name, color in IssueLabel.objects.filter(
            issue_id__in=ids, label__deleted_at__isnull=True
        ).values_list("issue_id", "label__name", "label__color"):
            self.labels[issue_id].append({"name": name, "color": color})
        self.reviews = {
            review.issue_id: review
            for review in InternalReview.objects.filter(issue_id__in=ids, closed_at__isnull=True)
        }
        self.seen = defaultdict(set)
        for review_id, member_id in ReviewSeen.objects.filter(review__in=self.reviews.values()).values_list(
            "review_id", "reviewer_id"
        ):
            self.seen[review_id].add(str(member_id))
        self.ready = set(
            ClientApproval.objects.filter(issue_id__in=ids, status=ClientApproval.READY).values_list(
                "issue_id", "state_id"
            )
        )
        self.changes = {}
        for approval in ClientApproval.objects.filter(issue_id__in=ids, status=ClientApproval.CHANGES).order_by(
            "created_at"
        ):
            self.changes[approval.issue_id] = approval
        self.rounds = Counter(
            ClientApproval.objects.filter(
                issue_id__in=ids, status=ClientApproval.CHANGES, counts_round=True
            ).values_list("issue_id", flat=True)
        )

    def note(self, issue, part):
        """The orange note after the client: why it matters now."""
        if part == "guardare":
            return "da guardare"
        review = self.reviews.get(issue.id)
        if review is not None and review.state_id == issue.state_id:
            waiting = [member for member in task_reviewers(issue) if member not in self.seen[review.id]]
            if waiting:
                names = [
                    user.first_name or user.display_name
                    for user in User.objects.filter(id__in=waiting).order_by("first_name")
                ]
                return f"correggi dopo che {' e '.join(names)} {'ha' if len(names) == 1 else 'hanno'} guardato"
        if (issue.id, issue.state_id) in self.ready:
            return "da mandare al cliente"
        changes = self.changes.get(issue.id)
        if changes is not None and changes.next_state_id == issue.state_id:
            # The same name as the card and the history: past the rounds of the contract, "giro extra 1", "giro extra 2".
            rounds = self.rounds.get(issue.id, 0)
            return f"correzioni del cliente, {round_name(rounds, included_rounds(issue))}" if rounds else (
                "correzioni del cliente"
            )
        return ""

    def row(self, issue, part):
        template, phase = self.bindings.get(issue.state_id, (None, None))
        client = self.client_of.get(issue.id)
        due = issue.target_date
        is_open = issue.state.group not in CLOSED_GROUPS
        published = self.published.get(issue.id)
        return {
            "id": str(issue.id),
            "project_id": str(issue.project_id),
            "code": f"{issue.project.identifier}-{issue.sequence_id}",
            "title": issue.name,
            "project_name": short_project_name(issue.project.name, client),
            "project_full_name": issue.project.name,
            "client": (
                {"id": str(client.id), "code": client.code, "name": client.name, "color": client.color}
                if client
                else None
            ),
            "phase": {
                "state_id": str(issue.state_id),
                "name": issue.state.name,
                "color": issue.state.color,
                "group": issue.state.group,
                "key": phase.key if phase else None,
                "client_phase": bool(phase and phase.back),
            },
            "due": due.isoformat() if due else None,
            "late": bool(is_open and due and due < self.day),
            "published": published.isoformat() if published else None,
            "priority": issue.priority or "none",
            "urgency": URGENCY.get(issue.priority or "none", URGENCY["none"])[0],
            "work_type": self.work_type.get(issue.id),
            "work_type_name": WORK_TYPES.get(self.work_type.get(issue.id), ""),
            "executor_ids": self.executors.get(issue.id, []),
            "labels": self.labels.get(issue.id, []),
            "part": part,
            "note": self.note(issue, part) if part in ("adesso", "guardare") else "",
            "template": template.key if template else None,
        }


def sort_key(row):
    return (PRIORITY_ORDER.get(row["priority"], 9), row["due"] or "9999", row["title"].lower())


def pass_of(issue, user):
    from plane.atlante.task_sheet import pass_state  # the sheet uses this module's neighbours

    return pass_state(issue, user)


def person_rows(workspace, user, day, with_pass=True):
    """The person's open rows: where it is their turn ("adesso", with the "ho finito" of the phase) and where
    they are a reviewer who has not looked yet ("guardare")."""
    visible = open_tasks(visible_tasks(workspace, user))
    now_ids = set(executed_by(visible, user.id).values_list("id", flat=True))
    look_ids = set(to_look_at(workspace, user)) - now_ids
    rows = Rows(visible.filter(id__in=now_ids | look_ids), user, day)
    result = []
    for issue in rows.issues:
        part = "adesso" if issue.id in now_ids else "guardare"
        row = rows.row(issue, part)
        if with_pass and part == "adesso":
            row["pass"] = pass_of(issue, user)
        result.append(row)
    return sorted(result, key=sort_key)


def came_back(part):
    """The task has come back to the person since they finished their part: back in the phase they left, or in one
    before it, or out of Fatto. Then it is to do again, not done (prova del pezzo 7, segnalazione B: whoever reopens
    it, whenever)."""
    issue, left, went = part.issue, part.from_state, part.to_state
    state = issue.state
    if state is None or left is None:
        return False
    if went is not None and went.group == "completed" and state.group not in ("completed", "cancelled"):
        return True
    return state.group not in ("completed", "cancelled") and state.sequence <= left.sequence


def latest_parts(workspace, user, start, end=None):
    """The last part done of each task by the person from `start` (to the day before `end`), leaving out the tasks that
    came back to them since."""
    parts = PartDone.objects.filter(member=user, issue__workspace=workspace, created_at__gte=start_of(start))
    if end is not None:
        parts = parts.filter(created_at__lt=start_of(end))
    latest = {}
    for part in parts.select_related("created_by", "from_state", "to_state", "issue__state").order_by("created_at"):
        latest[part.issue_id] = part
    return {issue_id: part for issue_id, part in latest.items() if not came_back(part)}


def done_rows(workspace, user, day, since):
    """The tasks where the person finished their part from `since` on, the latest first, once each; not the ones
    that came back to them since."""
    latest = latest_parts(workspace, user, since)
    visible = visible_tasks(workspace, user).filter(id__in=latest)
    rows = Rows(visible, user, day)
    result = []
    for issue in rows.issues:
        row = rows.row(issue, "fatta")
        part = latest[issue.id]
        row["done_at"] = part.created_at.isoformat()
        # Moved on by someone else: "passata da Davide a", not as if the person had done it.
        by = part.created_by
        row["done_by"] = (by.first_name or by.display_name) if by is not None and by.id != user.id else None
        result.append(row)
    return sorted(result, key=lambda row: row["done_at"], reverse=True)


def done_count(workspace, user, start, end, seen=None):
    """How many different tasks the person finished their part of, from `start` to the day before `end`; not the
    ones that came back to them since. `seen`: the ids of the tasks who looks can see, when it is someone else."""
    parts = latest_parts(workspace, user, start, end)
    return len(parts) if seen is None else sum(str(issue_id) in seen for issue_id in parts)


def coming_rows(workspace, user, day, exclude):
    """Il tuo lavoro: the open tasks on their way to the person (a later phase is theirs)."""
    user_id = str(user.id)
    roles_of_person = (
        ProjectRole.objects.of_members().filter(project__workspace=workspace, member=user).values("project_id")
    )
    candidates = (
        open_tasks(visible_tasks(workspace, user))
        .filter(Q(project_id__in=roles_of_person) | Q(atlante_roles__member=user))
        .exclude(id__in=exclude)
        .distinct()
    )
    issues = list(candidates.select_related("project", "state"))
    bindings = bindings_of({issue.state_id for issue in issues})
    roles = Roles(issues)
    kinds = dict(TaskType.objects.filter(issue_id__in=[issue.id for issue in issues]).values_list("issue_id", "kind"))
    coming = [issue.id for issue in issues if coming_to(issue, user_id, bindings, roles, kinds)]
    rows = Rows(Issue.issue_objects.filter(id__in=coming), user, day)
    return sorted((rows.row(issue, "arrivo") for issue in rows.issues), key=sort_key)


def record_part_done(issue, from_state_id):
    """The task left `from_state_id`: going forward, its executors there finished their part (PartDone). Called
    before the rule of the new phase changes the executors."""
    if not from_state_id or from_state_id == issue.state_id:
        return
    _, phase = bindings_of([from_state_id]).get(from_state_id, (None, None))
    if phase is None or not phase.executor:
        return
    states = {state.id: state for state in State.all_state_objects.filter(pk__in=[from_state_id, issue.state_id])}
    before, after = states.get(from_state_id), states.get(issue.state_id)
    if before is None or after is None or after.group == "cancelled":
        return
    if after.group != "completed" and after.sequence <= before.sequence:
        return
    members = IssueAssignee.objects.filter(issue=issue).values_list("assignee_id", flat=True)
    # Who moved the task on: the person, or someone else for them ("Chiusa da Davide", not "Hai finito").
    actor = get_current_user()
    by = actor if actor is not None and not actor.is_anonymous else None
    PartDone.objects.bulk_create(
        [
            PartDone(
                issue=issue,
                member_id=member_id,
                phase=phase.key,
                from_state_id=from_state_id,
                to_state_id=issue.state_id,
                created_by=by,
            )
            for member_id in members
        ]
    )
