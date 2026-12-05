# Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""The Home by role (screen 2, compito 03, pezzo 2; rules in design-system/sorgenti/regole_home.py of
zeta3-progetti): the sentence of the day, the week, the list "Da fare" and the panels on the right."""

import uuid
from collections import Counter, defaultdict
from datetime import date, timedelta
from types import SimpleNamespace

from django.db.models import Q
from django.utils import timezone

from plane.atlante import approvals
from plane.atlante.models import (
    ClientApproval,
    PhaseBinding,
    PhaseEntry,
    ProjectClient,
    ProjectRole,
    TaskDate,
    TaskRole,
)
from plane.atlante.notices import of_live_tasks
from plane.atlante.notifications_page import NEWEST, _clients_of, kind_of_notification, sentence, wake_up
from plane.atlante.my_work import (
    COORDINATES,
    EXECUTES,
    FOLLOWS,
    ROLE_WITH_ARTICLE,
    ROLE_WORK,
    SHOOTING_PHASE,
    Rows,
    bindings_of,
    day_label,
    day_name,
    days_text,
    done_rows,
    followed_projects,
    long_date,
    next_working_day,
    open_tasks,
    person_kind,
    person_rows,
    plural,
    previous_working_day,
    short_days_text,
    short_project_name,
    sort_key,
    start_of,
    team_people,
    visible_tasks,
    week_days,
    when_text,
)
from plane.atlante.phases import _deadline, _executors, today, urgency_of
from plane.atlante.project_templates import DATE_PHRASES, RESPONSIBLE, RESPONSIBLE_ROLE, ROLES, TEMPLATES
from plane.atlante.working_days import is_working_day
from plane.db.models import Issue, IssueActivity, IssueAssignee, IssueComment, Notification, Project, ProjectMember, User

# The panels of each kind of person (regole_home: "Quali pannelli"); the keys are those of "Gestisci widget".
PANELS = {
    EXECUTES: ["ti_chiedono", "tuoi_progetti"],
    FOLLOWS: ["da_assegnare", "approvazioni", "stato_progetti"],
    COORDINATES: ["da_assegnare", "chi_libero"],
}
WIDGET_PREFIX = "atlante_"
# Plane's widgets that are not in the Home at the start; one switches them on in "Gestisci widget" (regole_home).
PLANE_WIDGETS_OFF = ("quick_links", "recents", "my_stickies")
ASKS_LIMIT = 5
ROWS_PER_GROUP = 40  # the Home is not the whole list: Il tuo lavoro and the board have everything
FULL_DAY = 3  # deliveries in a day: the box is yellow, the person is full
# "Scegli editor e urgenza" (atlante_choose_role) takes the place of "Tocca a te", so it is here too (riprova del
# pezzo 9, giro 2, segnalazione 1); it leaves when the editor is chosen (notices.role_chosen).
ASKING_FIELDS = ("assignees", "atlante_phase", "atlante_choose_role", "atlante_can_fix", "atlante_client_changes")
MENTION_SENDER = "in_app:issue_activities:mentioned"


def panels_of(workspace, user, kind=None):
    kind = kind or person_kind(workspace, user)
    names = list(PANELS[kind])
    if kind == COORDINATES and followed_projects(workspace, user):
        names.insert(1, "approvazioni")
    return names


def widget_keys(workspace, user):
    """The panels the person can switch on and off in "Gestisci widget"."""
    return [f"{WIDGET_PREFIX}{name}" for name in panels_of(workspace, user)]


# Sentence: a list of pieces, (text, "b" bold | "r" late in red | None).


def capitalized(text):
    return text[:1].upper() + text[1:]


def next_day_word(day):
    """ "Domani" when the next working day is tomorrow, otherwise its name: "Lunedì"."""
    following = next_working_day(day)
    return "Domani" if following == day + timedelta(days=1) else capitalized(day_name(following))


def since_word(day):
    """ "Ti chiedono" counts from the working day before (#102): "ieri" when it is yesterday, otherwise its name
    ("venerdì" on Saturday, Sunday and Monday, the day before a holiday after it)."""
    previous = previous_working_day(day)
    if previous == day - timedelta(days=1):
        return "ieri"
    return day_name(previous) if (day - previous).days < 7 else day_label(previous)


def sentence_executes(rows, day):
    mine = [row for row in rows if row["part"] == "adesso"]
    today_iso, following = day.isoformat(), next_working_day(day).isoformat()
    today_count = sum(row["due"] == today_iso for row in mine)
    late = [row for row in mine if row["late"]]
    pieces = []
    if today_count:
        pieces += [("Oggi hai ", None), (plural(today_count, "consegna", "consegne"), "b")]
        if late:
            yesterday = previous_working_day(day).isoformat()
            since = " da ieri" if all(row["due"] == yesterday for row in late) else ""
            pieces += [(", più ", None), (f"{len(late)} in ritardo{since}", "r")]
        pieces.append((".", None))
    else:
        pieces.append(("Oggi non hai consegne", None))
        if late:
            pieces += [(", ma ", None), (f"{len(late)} {'è' if len(late) == 1 else 'sono'} in ritardo", "r")]
        pieces.append((".", None))
        later = sorted(row["due"] for row in mine if row["due"] and row["due"] > today_iso)
        if later:
            pieces.append((f" La prossima è {day_label(date.fromisoformat(later[0]))}.", None))
    urgent = sum(row["due"] == following and row["priority"] == "urgent" for row in mine)
    if urgent:
        how_many = "una urgente" if urgent == 1 else f"{urgent} urgenti"
        pieces.append((f" {next_day_word(day)} ne hai {how_many}.", None))
    return pieces


def to_confirm(approval, day):
    return approvals.silent_consent_due(approval, day) or (
        approval.status == ClientApproval.WAITING and approval.due_on == day
    )


def sentence_follows(rows, approvals_rows, day):
    mine = [row for row in rows if row["part"] == "adesso"]
    count = sum(row["due"] == day.isoformat() for row in mine)
    confirm = sum(1 for row in approvals_rows if row["to_confirm"] or row["due_today"])
    asked = plural(confirm, "approvazione da confermare", "approvazioni da confermare")
    if count and confirm:
        pieces = [("Oggi hai ", None), (plural(count, "task", "task"), "b"), (" e ", None), (asked, "b"), (".", None)]
    elif count:
        pieces = [("Oggi hai ", None), (plural(count, "task", "task"), "b"), (".", None)]
    elif confirm:
        pieces = [("Oggi hai ", None), (asked, "b"), (".", None)]
    else:
        pieces = [("Oggi non hai task.", None)]
    late = [row for row in mine if row["late"]]
    if len(late) == 1:
        pieces += [(" ", None), ("1 task è in ritardo", "r"), (f": {late[0]['title']}.", None)]
    elif late:
        pieces += [(" ", None), (f"{len(late)} task sono in ritardo", "r"), (".", None)]
    return pieces


def sentence_coordinates(counts):
    deliveries, releases, late, to_assign = counts
    first = []
    if deliveries:
        first.append((plural(deliveries, "consegna", "consegne"), "b"))
    if releases:
        first.append((plural(releases, "uscita", "uscite"), "b"))
    if first:
        pieces = [("In agenzia oggi ci sono ", None), first[0]]
        if len(first) == 2:
            pieces += [(" e ", None), first[1]]
        pieces.append((".", None))
    else:
        pieces = [("In agenzia oggi non ci sono consegne.", None)]
    nobody = "non ha ancora nessuno" if to_assign == 1 else "non hanno ancora nessuno"
    if late:
        pieces += [(" ", None), (f"{late} task {'è' if late == 1 else 'sono'} in ritardo", "r")]
        pieces.append((f" e {to_assign} {nobody}." if to_assign else ".", None))
    elif to_assign:
        pieces.append((f" {to_assign} task {nobody}.", None))
    return pieces


# The week


def week_cell(day, today_day):
    return {
        "date": day.isoformat(),
        "short": day_name(day, short=True),
        "number": day.day,
        "today": day == today_day,
        "past": day < today_day,
        "holiday": not is_working_day(day),
    }


def week_executes(rows, day):
    """Every day the person's deliveries (executor of the current phase); the days gone only what is late."""
    mine = [row for row in rows if row["part"] == "adesso" and row["due"]]
    days = week_days(day)
    cells = []
    for current in days:
        cell = week_cell(current, day)
        tasks = sorted((row for row in mine if row["due"] == current.isoformat()), key=sort_key)
        cell["tasks"] = (
            []
            if cell["holiday"]
            else [
                {
                    "id": row["id"],
                    "project_id": row["project_id"],
                    "title": row["title"],
                    "color": row["client"]["color"] if row["client"] else None,
                    "late": row["late"],
                }
                for row in tasks
            ]
        )
        cells.append(cell)
    following = [days[0] + timedelta(days=7 + offset) for offset in range(5)]
    later = sorted({row["due"] for row in mine if following[0].isoformat() <= row["due"] <= following[-1].isoformat()})
    deliveries = sum(following[0].isoformat() <= row["due"] <= following[-1].isoformat() for row in mine)
    return {
        "days": cells,
        "next": {"deliveries": deliveries, "days_text": days_text([date.fromisoformat(d) for d in later])},
    }


def scope_tasks(workspace, user, kind):
    """Who follows the clients counts the projects they are the Account of, who coordinates all of them."""
    tasks = open_tasks(visible_tasks(workspace, user))
    if kind == FOLLOWS:
        tasks = tasks.filter(project_id__in=followed_projects(workspace, user))
    return tasks


def week_counts(workspace, user, kind, day):
    tasks = scope_tasks(workspace, user, kind)
    days = week_days(day)
    following = [days[0] + timedelta(days=7 + offset) for offset in range(5)]
    span = (days[0], following[-1])
    due = Counter(tasks.filter(target_date__range=span).values_list("target_date", flat=True))
    out = Counter(
        TaskDate.objects.filter(issue__in=tasks, kind="pubblicazione", day__range=span).values_list("day", flat=True)
    )
    cells = []
    for current in days:
        cell = week_cell(current, day)
        cell["deliveries"] = 0 if cell["holiday"] else due[current]
        cell["releases"] = 0 if cell["holiday"] else out[current]
        cell["late"] = due[current] if current < day else 0
        cells.append(cell)
    return {
        "days": cells,
        "next": {
            "deliveries": sum(due[current] for current in following),
            "releases": sum(out[current] for current in following),
        },
    }


# The list "Da fare"


def bucket(row, day, following, friday):
    """In ritardo, Oggi, Domani (the next working day), Entro venerdì; None: not in the Home."""
    if not row["due"]:
        return "oggi" if row["part"] == "guardare" else None
    due = row["due"]
    if due < day.isoformat():
        return "ritardo"
    if due == day.isoformat():
        return "oggi"
    if due == following.isoformat():
        return "domani"
    if due <= friday.isoformat():
        return "settimana"
    # Who has to look at a work sees it now, whatever its delivery date.
    return "oggi" if row["part"] == "guardare" else None


def bucket_labels(day):
    following = next_working_day(day)
    friday = week_days(day)[-1]
    tomorrow = (
        f"Domani · {day_label(following)}"
        if following == day + timedelta(days=1)
        else capitalized(day_label(following))
    )
    return {
        "ritardo": "In ritardo",
        "oggi": f"Oggi · {day_label(day)}",
        "domani": tomorrow,
        "settimana": f"Entro venerdì {friday.day}",
        "fatte": "Fatte oggi",
    }


def capped(rows, limit=ROWS_PER_GROUP):
    """At most `limit` rows per group, the most urgent first; how many there are in each group."""
    counts, kept = Counter(row["bucket"] for row in rows), []
    shown = Counter()
    for row in sorted(rows, key=sort_key):
        if shown[row["bucket"]] < limit:
            shown[row["bucket"]] += 1
            kept.append(row)
    return kept, dict(counts)


def in_the_home(rows, day):
    following, friday = next_working_day(day), week_days(day)[-1]
    result = []
    for row in rows:
        group = bucket(row, day, following, friday)
        if group:
            result.append({**row, "bucket": group})
    return result


def team_rows(workspace, user, kind, day):
    """ "Del team": the tasks of the people of the projects followed (or all of them), with their executor."""
    following, friday = next_working_day(day), week_days(day)[-1]
    tasks = scope_tasks(workspace, user, kind).filter(issue_assignee__deleted_at__isnull=True).distinct()
    tasks = tasks.filter(target_date__lte=friday)
    rows = Rows(tasks, user, day)
    result = []
    for issue in rows.issues:
        row = rows.row(issue, "team")
        group = bucket(row, day, following, friday)
        if group and row["executor_ids"]:
            result.append({**row, "bucket": group})
    return sorted(result, key=sort_key)


# The panels


def asks_panel(workspace, user, day):
    """ "Ti chiedono": from the start of the working day before, a task given to you, corrections on yours, your
    name with @. Unread only: the click opens the task and the notice leaves the panel."""
    since = start_of(previous_working_day(day))
    # A notice put off is not here until it comes back, and then it is a new one (Rick, 5 November 2026).
    wake_up(workspace, user)
    notices = (
        of_live_tasks(
            Notification.objects.filter(
                receiver=user, workspace=workspace, created_at__gte=since, read_at__isnull=True, archived_at__isnull=True
            )
        )
        .exclude(snoozed_till__gt=timezone.now())
        .filter(asking(user))
        .select_related("triggered_by")
        .order_by(*NEWEST)
    )
    rows = []
    total = notices.count()
    shown = list(notices[:ASKS_LIMIT])
    _, client_names = _clients_of(shown)
    for notice in shown:
        data = notice.data or {}
        activity = data.get("issue_activity") or {}
        field = activity.get("field")
        actor = notice.triggered_by
        by_bot = actor is None or actor.is_bot
        name = "" if by_bot else (actor.first_name or actor.display_name)
        # The same sentence as the page Notifiche (notifications_page.py).
        page_kind = kind_of_notification(notice)
        client_id = ((data.get("atlante") or {}).get("client_id")) or None
        text = sentence(notice, page_kind, name or "Atlante", client_names.get(client_id))
        kind = {"menzione": "menzione", "correzioni": "correzioni"}.get(page_kind, "tocca")
        rows.append(
            {
                "id": str(notice.id),
                "kind": kind,
                "text": text,
                "issue_id": str(notice.entity_identifier) if notice.entity_identifier else None,
                "project_id": str(notice.project_id) if notice.project_id else None,
                "actor": None if by_bot else {"id": str(actor.id), "name": name, "avatar_url": actor.avatar_url},
                "client_actor": field == "atlante_client_changes",
                "when": when_text(notice.created_at, day),
                "client": None,
            }
        )
    ids = [uuid.UUID(row["issue_id"]) for row in rows if row["issue_id"]]
    clients = Rows(visible_tasks(workspace, user).filter(id__in=ids), user, day).client_of
    for row in rows:
        client = clients.get(uuid.UUID(row["issue_id"])) if row["issue_id"] else None
        row["client"] = {"code": client.code, "color": client.color} if client else None
    return {"count": total, "rows": rows, "since": since_word(day)}


def asking(user):
    """Atlante's notices of these kinds, Plane's assignee notice only for the new assignee (it also goes to who
    follows the task), the mentions."""
    atlante = Q(data__issue_activity__field__in=ASKING_FIELDS[1:])
    assigned = Q(data__issue_activity__field="assignees", data__issue_activity__new_identifier=str(user.id))
    return atlante | assigned | Q(sender=MENTION_SENDER)


def mention_excerpt(activity):
    activity_id = activity.get("id")
    if not activity_id:
        return ""
    comment_id = IssueActivity.objects.filter(pk=activity_id).values_list("issue_comment_id", flat=True).first()
    text = IssueComment.objects.filter(pk=comment_id).values_list("comment_stripped", flat=True).first() or ""
    text = " ".join(text.split())
    return text if len(text) <= 60 else f"{text[:59]}…"


def own_clients(project_ids):
    """The client of each project itself, not the one of a task of it."""
    links = ProjectClient.objects.filter(project_id__in=project_ids).select_related("client")
    return {
        str(link.project_id): {
            "id": str(link.client.id),
            "code": link.client.code,
            "name": link.client.name,
            "color": link.client.color,
        }
        for link in links
    }


def projects_panel(rows, own=None):
    """ "I tuoi progetti": where you execute at least one open task, the most first. Each with the client of the
    project: a task with a client of its own does not rename it ("Gamma Palestre · Produzione video (prova)" where
    the menu says "Produzione video (prova)", Rick's test of the pezzo 5). `own`: project id -> client, read when
    not given."""
    counts, info = Counter(), {}
    for row in rows:
        if row["part"] != "adesso":
            continue
        counts[row["project_id"]] += 1
        info[row["project_id"]] = {"full_name": row.get("project_full_name") or row["project_name"]}
    own = own_clients(list(info)) if own is None else own
    for project_id, entry in info.items():
        client = own.get(project_id)
        entry["client"] = client
        entry["name"] = short_project_name(entry["full_name"], SimpleNamespace(name=client["name"]) if client else None)
    # Two projects that would read the same ("Beta Moda · Social" and "Beta Moda: social"): their real names.
    same = Counter(((entry["client"] or {}).get("id"), entry["name"].lower()) for entry in info.values())
    for entry in info.values():
        if same[((entry["client"] or {}).get("id"), entry["name"].lower())] < 2:
            entry["full_name"] = None
    return [
        {"project_id": project_id, **info[project_id], "count": count}
        for project_id, count in sorted(counts.items(), key=lambda item: (-item[1], info[item[0]]["name"]))
    ]


def to_assign_panel(workspace, user, kind, day):
    """ "Da assegnare" (table 14): a phase that gives the work, and nobody has it."""
    tasks = scope_tasks(workspace, user, kind)
    giving = []
    for binding in PhaseBinding.objects.filter(project__workspace=workspace, state__deleted_at__isnull=True):
        template = TEMPLATES.get(binding.template)
        phase = template.phase(binding.phase) if template else None
        if phase is not None and phase.executor:
            giving.append(binding.state_id)
    tasks = tasks.filter(state_id__in=giving).exclude(
        id__in=IssueAssignee.objects.filter(issue__workspace=workspace).values("issue_id")
    )
    rows = Rows(tasks, user, day)
    result = []
    for issue in rows.issues:
        row = rows.row(issue, "assegnare")
        _, phase = rows.bindings[issue.state_id]
        name, days = urgency_of(issue)
        row["urgency_label"] = f"{name} ({days} gg)" if days else name
        row["missing"] = ROLE_WITH_ARTICLE.get(phase.executor, ROLES.get(phase.executor, phase.executor))
        result.append(row)
    return sorted(result, key=sort_key)


def projects_without_account_panel(workspace, user, kind):
    """ "Progetti senza Account" (design system, table 14: "Responsabile mancante"; Rick, 10 November, second round):
    the projects without an Account that have open tasks nobody follows (no responsible person chosen on them). Such
    a task sends "Da assegnare" and the client's reminders to nobody. The trouble is of the project, so one row for
    each project, with how many of those tasks it has: the Home links it to the place where the Account is chosen.
    Only for who coordinates (admins and project managers), among the tasks they see; None for the others. Always
    there when it has something: it is not one of the panels of "Gestisci widget". The most tasks first."""
    if kind != COORDINATES:
        return None
    with_account = (
        ProjectRole.objects.of_members().filter(project__workspace=workspace, role=RESPONSIBLE_ROLE).values("project_id")
    )
    chosen = TaskRole.objects.filter(issue__workspace=workspace, role=RESPONSIBLE).values("issue_id")
    tasks = scope_tasks(workspace, user, kind).exclude(project_id__in=with_account).exclude(id__in=chosen)
    counts = Counter(str(project_id) for project_id in tasks.values_list("project_id", flat=True))
    if not counts:
        return {"count": 0, "rows": []}
    own = own_clients(list(counts))
    rows = [
        {
            "project_id": str(project.id),
            "name": project.name,
            "client": (
                {"code": own[str(project.id)]["code"], "color": own[str(project.id)]["color"]}
                if str(project.id) in own
                else None
            ),
            "tasks": counts[str(project.id)],
        }
        for project in Project.objects.filter(id__in=list(counts))
    ]
    rows.sort(key=lambda row: (-row["tasks"], row["name"].lower()))
    return {"count": len(rows), "rows": rows}


def approval_status(row):
    """(text, "warning" | None) under the title (table 15)."""
    if row["to_confirm"]:
        return "Silenzio-assenso da confermare", "warning"
    if row["consent"]:
        return "Serve il sì esplicito del cliente", None
    days = row["days_left"]
    if days is None:
        return "Dal cliente", None
    if days <= 0:
        return "Dal cliente · scade oggi", "warning"
    return f"Dal cliente · {'resta 1 giorno' if days == 1 else f'restano {days} giorni'}", None


def approvals_panel(workspace, user, day):
    """ "Approvazioni dei clienti in attesa": the works sent to the client (not the ones still to send) of the
    tasks the person is responsible for (table 15)."""
    from plane.atlante.phase_views import home_tasks  # the views import this module

    rows = []
    for row in home_tasks(user, workspace.slug)["approvals"]:
        if row["ready"]:
            continue
        status, tone = approval_status(row)
        rows.append(
            {
                "id": row["id"],
                "project_id": row["project_id"],
                "title": row["name"],
                "client": {"code": row["client_code"], "color": row["client_color"]} if row["client_code"] else None,
                "status": status,
                "tone": tone,
                "to_confirm": row["to_confirm"],
                "due_today": row["days_left"] == 0,
            }
        )
    return rows


def projects_state_panel(workspace, user, day):
    """ "Stato dei tuoi progetti": open tasks, late ones, and this week's deliveries that went on."""
    projects = followed_projects(workspace, user)
    days = week_days(day)
    result = []
    for project in Project.objects.filter(id__in=projects).order_by("name"):
        seen = visible_tasks(workspace, user).filter(project=project)
        tasks = open_tasks(seen)
        # Only the tasks the person sees: an Account who is a guest sees only some (security reviewer, fine 0.5,
        # point 4).
        entries = PhaseEntry.objects.filter(issue__in=seen, deadline__range=(days[0], days[-1]))
        total = entries.count()
        done = sum(
            1
            for entry in entries
            if PhaseEntry.objects.filter(issue_id=entry.issue_id, created_at__gt=entry.created_at).exists()
            or entry.issue.state.group == "completed"
        )
        client_row = Rows(tasks[:1], user, day) if tasks.exists() else None
        client = next(iter(client_row.client_of.values()), None) if client_row else None
        result.append(
            {
                "project_id": str(project.id),
                "name": project.name,
                "client": {"code": client.code, "color": client.color} if client else None,
                "open": tasks.count(),
                "late": tasks.filter(target_date__lt=day).count(),
                "done": done,
                "total": total,
            }
        )
    return result


def work_of(member_id, roles_by_member):
    counts = roles_by_member.get(member_id, Counter())
    labels = []
    for role, _ in sorted(
        counts.items(), key=lambda item: (-item[1], list(ROLES).index(item[0]) if item[0] in ROLES else 99)
    ):
        label = ROLE_WORK.get(role)
        if label and label not in labels:
            labels.append(label)
    return " e ".join(labels[:2])


def shooting_days(workspace, user, days):
    """{(member id, day): title}: the person who shoots (the executor of "Da girare") has the day full."""
    result = {}
    dates = TaskDate.objects.filter(
        kind="riprese", day__range=(days[0], days[-1]), issue__in=open_tasks(visible_tasks(workspace, user))
    ).select_related("issue", "issue__state")
    for date_row in dates:
        issue = date_row.issue
        bindings = bindings_of([issue.state_id])
        template, phase = bindings.get(issue.state_id, (None, None))
        if template is None:
            continue
        keys = [step.key for step in template.phases]
        if SHOOTING_PHASE not in keys or keys.index(phase.key) > keys.index(SHOOTING_PHASE):
            continue
        if phase.key == SHOOTING_PHASE:
            ids = [str(m) for m in IssueAssignee.objects.filter(issue=issue).values_list("assignee_id", flat=True)]
        else:
            ids = [str(m) for m in _executors(issue, template.phase(SHOOTING_PHASE))[0]]
        for member_id in ids:
            result[(member_id, date_row.day)] = issue.name
    return result


def free_panel(workspace, user, day):
    """ "Chi è libero questa settimana": deliveries of every person of the team each day, the freest first."""
    days = week_days(day)
    tasks = open_tasks(visible_tasks(workspace, user)).filter(target_date__range=(days[0], days[-1]))
    per_box = defaultdict(list)
    for issue_id, title, due, member_id, project_id, identifier, sequence in IssueAssignee.objects.filter(
        issue__in=tasks
    ).values_list(
        "issue_id",
        "issue__name",
        "issue__target_date",
        "assignee_id",
        "issue__project_id",
        "issue__project__identifier",
        "issue__sequence_id",
    ):
        per_box[(str(member_id), due)].append(
            {"id": str(issue_id), "project_id": str(project_id), "title": title, "code": f"{identifier}-{sequence}"}
        )
    shooting = shooting_days(workspace, user, days)
    roles_by_member = defaultdict(Counter)
    for member_id, role in (
        ProjectRole.objects.of_members()
        .filter(project__workspace=workspace, project__deleted_at__isnull=True, project__archived_at__isnull=True)
        .values_list("member_id", "role")
    ):
        roles_by_member[str(member_id)][role] += 1
    # The people of the projects the person sees: who coordinates a part of the agency sees that team.
    projects = visible_tasks(workspace, user).values("project_id")
    team = set(
        ProjectMember.objects.filter(project_id__in=projects, is_active=True, role__gte=15).values_list(
            "member_id", flat=True
        )
    )
    people = []
    for membership in team_people(workspace).filter(member_id__in=team):
        member = membership.member
        member_id = str(member.id)
        boxes = []
        for current in days:
            listed = per_box.get((member_id, current), [])
            boxes.append(
                {
                    "date": current.isoformat(),
                    "count": len(listed),
                    "full": len(listed) >= FULL_DAY or (member_id, current) in shooting,
                    "shooting": shooting.get((member_id, current)),
                    "holiday": not is_working_day(current),
                    "tasks": listed,
                }
            )
        people.append(
            {
                "id": member_id,
                "name": member.first_name or member.display_name,
                "avatar_url": member.avatar_url,
                "work": work_of(member_id, roles_by_member),
                "week": sum(box["count"] for box in boxes),
                "boxes": boxes,
            }
        )
    people.sort(key=lambda person: (person["week"], person["name"].lower()))
    return {"days": [week_cell(current, day) for current in days], "people": people}


def due_sentence(issue, rule, due, day, urgency):
    """The delivery of "Assegna", saying where its day comes from (#103, Rick, 26 November): the video's delivery for
    a cover, a date of the task, or the urgency; ", già passata" whenever the day is before today. A day of another
    month says the month too (Rick, 26 November): "lunedì 26, già passata" on 26 November looked like today."""
    if due is None:
        return ""
    label = day_label(due) if (due.year, due.month) == (day.year, day.month) else long_date(due)
    when = label + (", già passata" if due < day else "")
    kind = rule[0] if rule else "urgenza"
    if kind == "padre":
        parent = Issue.all_objects.filter(pk=issue.parent_id).values_list("target_date", flat=True).first()
        if parent:
            return f"La consegna è quella del video: {when}."
        return f"Il video non ha ancora una consegna. {urgency}: se la assegni oggi, la consegna è {when}."
    if kind == "data" and TaskDate.objects.filter(issue=issue, kind=rule[1]).exists():
        return f"La consegna viene dalla data {DATE_PHRASES[rule[1]]}: {when}."
    if kind in ("lavorativi", "calendario"):
        return f"Se la assegni oggi, la consegna è {when}."
    return f"{urgency}: se la assegni oggi, la consegna è {when}"


def assign_menu(issue, user, day):
    """ "Assegna" (screen 2): who does the work of the phase, the freest first, and the delivery if assigned
    today."""
    day = day or today()
    template, phase = bindings_of([issue.state_id]).get(issue.state_id, (None, None))
    if phase is None or not phase.executor:
        return None
    due, _ = _deadline(issue, phase.deadline, day) if phase.deadline else (None, "")
    name, days_count = urgency_of(issue)
    workspace = issue.workspace
    members = set(
        str(m)
        for m in ProjectMember.objects.filter(
            project_id=issue.project_id, is_active=True, role__gte=15, member__is_bot=False
        ).values_list("member_id", flat=True)
    )
    with_role = set(
        str(m)
        for m in ProjectRole.objects.filter(project__workspace=workspace, role=phase.executor).values_list(
            "member_id", flat=True
        )
    )
    end = due or week_days(day)[-1]
    window = [day + timedelta(days=offset) for offset in range((end - day).days + 1)]
    window = [current for current in window if is_working_day(current)]
    load = defaultdict(Counter)
    for member_id, target in IssueAssignee.objects.filter(
        issue__in=open_tasks(visible_tasks(workspace, user)), issue__target_date__range=(day, end)
    ).values_list("assignee_id", "issue__target_date"):
        load[str(member_id)][target] += 1

    def person(member):
        member_id = str(member.id)
        per_day = load.get(member_id, Counter())
        total = sum(per_day.values())
        free = [current for current in window if not per_day.get(current)]
        full = [current for current in window if per_day.get(current, 0) >= FULL_DAY]
        status = (
            f"giorno pieno: {day_name(full[0])}"
            if full
            else (f"{'giorno libero' if len(free) == 1 else 'liberi'}: {short_days_text(free)}" if free else "")
        )
        detail = f"{plural(total, 'consegna', 'consegne')} fino a {day_name(end)}"
        return {
            "id": member_id,
            "name": member.first_name or member.display_name,
            "avatar_url": member.avatar_url,
            "total": total,
            "detail": f"{detail} · {status}" if status else detail,
            "full": bool(full),
        }

    users = User.objects.filter(id__in=members)
    candidates = sorted(
        (person(member) for member in users if str(member.id) in with_role),
        key=lambda p: (p["total"], p["name"].lower()),
    )
    everybody = sorted((person(member) for member in users), key=lambda p: (p["name"].lower()))
    urgency = f"{name} ({days_count} gg)" if days_count else name
    return {
        "issue_id": str(issue.id),
        "title": issue.name,
        "due_text": due_sentence(issue, phase.deadline, due, day, urgency),
        "work": ROLE_WORK.get(phase.executor, ROLES.get(phase.executor, phase.executor)),
        "candidates": candidates,
        "everybody": everybody,
    }


def home_payload(workspace, user, day=None):
    day = day or today()
    kind = person_kind(workspace, user)
    done = done_rows(workspace, user, day, day)
    # A task finished today stays in "Fatte oggi" until tomorrow, even if a later phase is the person's again (in
    # Revisione interna who corrects): the next day it is back in the list, with its note.
    finished = {row["id"] for row in done}
    rows = [row for row in person_rows(workspace, user, day) if row["id"] not in finished]
    panels = panels_of(workspace, user, kind)
    payload = {
        "today": day.isoformat(),
        "date_text": long_date(day),
        "name": user.first_name or user.display_name,
        "kind": kind,
        "panels": panels,
        "buckets": bucket_labels(day),
        "done_today": done,
    }
    payload["mine"], payload["mine_counts"] = capped(in_the_home(rows, day))
    payload["team"], payload["team_counts"] = capped(team_rows(workspace, user, kind, day) if kind != EXECUTES else [])
    approvals_rows = approvals_panel(workspace, user, day) if "approvazioni" in panels else []
    if kind == EXECUTES:
        payload["sentence"] = sentence_executes(rows, day)
        payload["week"] = week_executes(rows, day)
    else:
        payload["week"] = week_counts(workspace, user, kind, day)
        if kind == FOLLOWS:
            payload["sentence"] = sentence_follows(rows, approvals_rows, day)
        else:
            tasks = scope_tasks(workspace, user, kind)
            counts = (
                tasks.filter(target_date=day).count(),
                TaskDate.objects.filter(issue__in=tasks, kind="pubblicazione", day=day).count(),
                tasks.filter(target_date__lt=day).count(),
                len(to_assign_panel(workspace, user, kind, day)),
            )
            payload["sentence"] = sentence_coordinates(counts)
    payload["ti_chiedono"] = asks_panel(workspace, user, day) if "ti_chiedono" in panels else None
    payload["tuoi_progetti"] = projects_panel(rows) if "tuoi_progetti" in panels else None
    payload["da_assegnare"] = to_assign_panel(workspace, user, kind, day) if "da_assegnare" in panels else None
    payload["approvazioni"] = approvals_rows if "approvazioni" in panels else None
    payload["stato_progetti"] = projects_state_panel(workspace, user, day) if "stato_progetti" in panels else None
    payload["chi_libero"] = free_panel(workspace, user, day) if "chi_libero" in panels else None
    payload["progetti_senza_account"] = projects_without_account_panel(workspace, user, kind)
    return payload
