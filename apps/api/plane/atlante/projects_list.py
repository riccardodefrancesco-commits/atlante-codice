# Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""The list of projects (screen 4 of release 0.5, compito 03, pezzo 6; design-system/sorgenti/regole_progetti.py
and docs/proposta-elenco-progetti.md of zeta3-progetti, approved by Rick on 28 October 2026).

For every project a person can see: its client, its kind of work, its Account and who works on it, how many tasks
are open and late, the next release and the progress. The progress of the continuous projects (Social, Video,
Video YouTube, ADV) counts the tasks with the delivery in the month; the one of the projects with an end (Brand,
Sito, Grafica, Onboarding cliente) counts the whole project. The client sheet uses the same rule
(services.client_projects)."""

from collections import defaultdict
from datetime import timedelta

from django.db.models import Count, Q

from plane.atlante.client_images import versions
from plane.atlante.models import PlaneCover, ProjectClient, ProjectRole, ProjectTemplate, TaskDate
from plane.atlante.my_work import CLOSED_GROUPS, day_name
from plane.atlante.phases import MONTHS, to_whom, today
from plane.atlante.project_templates import RESPONSIBLE_ROLE
from plane.db.models import Issue, Project, ProjectMember, User, WorkspaceMember

ADMIN = 20
# The short name of the kind of work on the cards and in the filter (regole_progetti.TIPI).
KIND_NAMES = {
    "post": "Social",
    "video": "Video",
    "youtube": "Video YouTube",
    "adv": "ADV",
    "brand": "Brand",
    "sito": "Sito",
    "grafica": "Grafica",
    "onboarding": "Onboarding cliente",
}
# A Social project never ends: "9 di 14 fatte a ottobre" says something, "412 di 430" does not (Rick, 28 October).
CONTINUOUS = frozenset(("post", "video", "youtube", "adv"))
# The next release with only the day when it is this week: "gio 29"; further on also the month: "gio 12 nov".
SAME_WEEK_DAYS = 6


def project_tasks():
    """The tasks of the projects as Plane counts them (no drafts, no archived tasks, no requests to accept), also in
    the archived projects: Plane's issue_objects leaves those out, and an archived card would say "0 di 0"."""
    return Issue.objects.exclude(state__group="triage").exclude(archived_at__isnull=False).exclude(is_draft=True)


def is_admin(workspace, user):
    return WorkspaceMember.objects.filter(workspace=workspace, member=user, is_active=True, role=ADMIN).exists()


def release_text(day, now):
    """ "oggi", "gio 29", "gio 12 nov"."""
    if day == now:
        return "oggi"
    text = f"{day_name(day, short=True)} {day.day}"
    if (day - now).days > SAME_WEEK_DAYS:
        text += f" {MONTHS[day.month - 1][:3]}"
    return text


def progress_of(project_ids, templates, now, archived=()):
    """{project id: (done, total, month or None)}. Continuous projects: the tasks with the delivery in the month
    of `now`; the others, the projects without a template and the archived ones (their month is over): the whole
    project. Cancelled tasks count in neither."""
    project_ids = list(project_ids)
    archived = set(archived)
    continuous = [pid for pid in project_ids if templates.get(pid) in CONTINUOUS and pid not in archived]
    whole = [pid for pid in project_ids if pid not in set(continuous)]
    first = now.replace(day=1)
    following = (first + timedelta(days=32)).replace(day=1)
    tasks = project_tasks().exclude(state__group="cancelled")
    counts = {}
    for ids, month_filter, month in (
        (continuous, Q(target_date__gte=first, target_date__lt=following), MONTHS[now.month - 1]),
        (whole, Q(), None),
    ):
        if not ids:
            continue
        rows = (
            tasks.filter(month_filter, project_id__in=ids)
            .values("project_id")
            .annotate(total=Count("id"), done=Count("id", filter=Q(state__group="completed")))
        )
        found = {row["project_id"]: (row["done"], row["total"]) for row in rows}
        for pid in ids:
            done, total = found.get(pid, (0, 0))
            counts[pid] = (done, total, month)
    return counts


def progress_texts(done, total, month):
    """ "9 di 14 fatte a ottobre" on the card, "9 di 14 a ottobre" in the list; "18 di 30 fatte" for the
    projects with an end; "Nessuna task" (a novembre) where there is none to count, never "0 di 0" (prova del
    pezzo 6); "1 di 4 fatta", one done is singular (riprova del pezzo 6)."""
    after = f" {to_whom(month)}" if month else ""
    if not total:
        return f"Nessuna task{after}", f"Nessuna task{after}"
    done_word = "fatta" if done == 1 else "fatte"
    return f"{done} di {total} {done_word}{after}", f"{done} di {total}{after}"


GUEST = 5


def visible_projects(workspace, user):
    """The projects a person can see, with whether they are in it, and the ones where they are a guest who sees only
    their own tasks: today the projects they are in, every one for the admin. From release 0.6 the panel of the
    permissions decides."""
    memberships = ProjectMember.objects.filter(
        workspace=workspace, member=user, is_active=True, project__deleted_at__isnull=True
    )
    member_of = set(memberships.values_list("project_id", flat=True))
    projects = Project.objects.filter(workspace=workspace)
    admin = is_admin(workspace, user)
    if not admin:
        projects = projects.filter(id__in=member_of)
    limited = (
        set()
        if admin
        else set(
            memberships.filter(role=GUEST, project__guest_view_all_features=False).values_list("project_id", flat=True)
        )
    )
    return list(projects), member_of, limited


def chosen_images(projects):
    """The projects whose image was chosen by somebody: not the one Plane put there at random before piece 6
    (PlaneCover), nor none."""
    random = {
        cover.project_id: cover
        for cover in PlaneCover.objects.filter(project_id__in=[project.id for project in projects])
    }
    chosen = set()
    for project in projects:
        if not (project.cover_image_asset_id or project.cover_image):
            continue
        cover = random.get(project.id)
        if cover and cover.matches(project):
            continue
        chosen.add(project.id)
    return chosen


def project_rows(workspace, user):
    projects, member_of, limited = visible_projects(workspace, user)
    ids = [project.id for project in projects]
    now = today()
    clients = {
        link.project_id: link.client
        for link in ProjectClient.objects.filter(project_id__in=ids, client__deleted_at__isnull=True).select_related(
            "client"
        )
    }
    # The versions of the logo and the symbol: also a guest, who does not see the list of the clients, gets the
    # squares of their projects.
    images = versions({client.id for client in clients.values()})
    templates = dict(ProjectTemplate.objects.filter(project_id__in=ids).values_list("project_id", "template"))
    accounts, people = {}, defaultdict(set)
    for project_id, role, member_id in ProjectRole.objects.filter(project_id__in=ids).values_list(
        "project_id", "role", "member_id"
    ):
        if role == RESPONSIBLE_ROLE:
            accounts.setdefault(project_id, member_id)
        else:
            people[project_id].add(member_id)
    active = set(
        ProjectMember.objects.filter(project_id__in=ids, is_active=True).values_list("project_id", "member_id")
    )
    # Open and late: as in the client sheet, the tasks not done or cancelled, late with the delivery before today.
    open_filter = ~Q(state__group__in=CLOSED_GROUPS)
    numbers = {
        row["project_id"]: row
        for row in project_tasks()
        .filter(project_id__in=ids)
        .values("project_id")
        .annotate(
            open=Count("id", filter=open_filter),
            late=Count("id", filter=open_filter & Q(target_date__lt=now)),
        )
    }
    releases = {}
    # The next release: the first publication from today on, of a task not cancelled.
    tasks = project_tasks().filter(project_id__in=ids).exclude(state__group="cancelled").values("id")
    for project_id, day in (
        TaskDate.objects.filter(issue_id__in=tasks, kind="pubblicazione", day__gte=now)
        .order_by("day")
        .values_list("issue__project_id", "day")
    ):
        releases.setdefault(project_id, day)
    progress = progress_of(ids, templates, now, [project.id for project in projects if project.archived_at])
    chosen = chosen_images(projects)
    # Who works on it, by first name: the same order on every card.
    names = {
        user_id: (first or display or "").lower()
        for user_id, first, display in User.objects.filter(
            id__in={member for members in people.values() for member in members}
        ).values_list("id", "first_name", "display_name")
    }
    rows = []
    for project in projects:
        client = clients.get(project.id)
        template = templates.get(project.id)
        account = accounts.get(project.id)
        done, total, month = progress.get(project.id, (0, 0, None))
        card_text, list_text = progress_texts(done, total, month)
        release = releases.get(project.id)
        hidden = project.id in limited
        working = [
            str(member)
            for member in sorted(people[project.id], key=lambda member: (names.get(member, ""), str(member)))
            if member != account and (project.id, member) in active
        ]
        rows.append(
            {
                "id": str(project.id),
                "member": project.id in member_of,
                "client": (
                    {
                        "id": str(client.id),
                        "code": client.code,
                        "name": client.name,
                        "color": client.color,
                        "images": images.get(client.id, {}),
                    }
                    if client
                    else None
                ),
                "template": template,
                "kind": KIND_NAMES.get(template),
                "continuous": template in CONTINUOUS,
                "account": str(account) if account else None,
                "people": working,
                # A guest who sees only their own tasks does not get the numbers of the others (security reviewer):
                # no number at all, not a zero that says "nothing open" (riprova del pezzo 6).
                "limited": hidden,
                "open": None if hidden else numbers.get(project.id, {}).get("open", 0),
                "late": None if hidden else numbers.get(project.id, {}).get("late", 0),
                "release": None if hidden or not release else release.isoformat(),
                "release_text": None if hidden or not release else release_text(release, now),
                "done": None if hidden else done,
                "total": None if hidden else total,
                "month": None if hidden else month,
                "progress_text": "" if hidden else card_text,
                "progress_short": "" if hidden else list_text,
                "chosen_image": project.id in chosen,
            }
        )
    return rows
