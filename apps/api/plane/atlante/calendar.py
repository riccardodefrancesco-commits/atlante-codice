# Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""The calendars of release 0.5 (compito 03, pezzo 3; design-system/sorgenti/gen10.py and gen11.py of
zeta3-progetti): Il tuo lavoro, view Calendar (screen 3), and the calendar of the project (screen 6). One piece:
the same days and the same blocks, only the tasks change. The rows are the ones of the Home and of Il tuo lavoro
(my_work.py), placed on the date the person looks at: the delivery (consegna) or the publication."""

from datetime import date, timedelta

from plane.atlante.models import PartDone, TaskDate
from plane.atlante.my_work import (
    CLOSED_GROUPS,
    PRIORITY_ORDER,
    Rows,
    came_back,
    coming_rows,
    day_label,
    day_name,
    person_rows,
    visible_tasks,
)
from plane.atlante.phases import ROME, today
from plane.db.models import Issue, User

DELIVERY, PUBLICATION = "consegna", "pubblicazione"
WHICH = (DELIVERY, PUBLICATION)
# The longest range one call answers: a month seen with the days of the weeks around it.
MAX_DAYS = 62
LATE, TODO, COMING, DONE = "rit", "", "arrivo", "fatta"
# Inside a day: the late ones, the ones to do by urgency, the ones on the way, the done ones at the bottom.
STATE_ORDER = {LATE: 0, TODO: 1, COMING: 2, DONE: 3}
# "Arriva a te dopo il montaggio": the phase the task is in now; the others by their name.
AFTER_PHASE = {
    "montaggio": "il montaggio",
    "grafica": "la grafica",
    "grafica_copertina": "la copertina",
    "da_girare": "le riprese",
    "script": "lo script",
    "approvazione_script": "l'approvazione dello script",
    "approvazione_cliente": "l'approvazione del cliente",
    "revisione_interna": "la revisione interna",
}


def date_range(start, end):
    """The two days of the request, checked: the first not after the last, at most MAX_DAYS apart."""
    first, last = date.fromisoformat(start), date.fromisoformat(end)
    if last < first or (last - first).days > MAX_DAYS:
        raise ValueError
    return first, last


def place(row, which):
    return row["due"] if which == DELIVERY else row["published"]


def short_day(day):
    """ "gio 29"."""
    return f"{day_name(day, short=True)} {day.day}"


def dates_text(row):
    """ "Consegna gio 29 · pubblicazione lun 2"."""
    parts = []
    if row["due"]:
        parts.append(f"Consegna {short_day(date.fromisoformat(row['due']))}")
    if row["published"]:
        word = "pubblicazione" if parts else "Pubblicazione"
        parts.append(f"{word} {short_day(date.fromisoformat(row['published']))}")
    return " · ".join(parts)


def late_text(row, day):
    """ "in ritardo da ieri", "in ritardo da lunedì 26"."""
    if not row["late"]:
        return ""
    due = date.fromisoformat(row["due"])
    return "in ritardo da ieri" if due == day - timedelta(days=1) else f"in ritardo da {day_label(due)}"


def before_you(rows, day):
    """For the tasks on the way: who works on them now, in which phase, and what comes to the person after it (the
    box of Plane that opens passing over the block)."""
    if not rows:
        return
    ids = [row["id"] for row in rows]
    people = {
        str(user.id): user.first_name or user.display_name
        for user in User.objects.filter(id__in={member for row in rows for member in row["executor_ids"]})
    }
    parents = dict(parent_codes(ids))
    for row in rows:
        work = AFTER_PHASE.get(row["phase"]["key"])
        row["before"] = {
            "after": f"Arriva a te dopo {work}" if work else f"Arriva a te dopo «{row['phase']['name']}»",
            "people": [people[member] for member in row["executor_ids"] if member in people],
            "phase": row["phase"]["name"],
            "late": late_text(row, day),
            "dates": dates_text(row),
            "cover_of": parents.get(row["id"], ""),
        }


def parent_codes(ids):
    """ "ALFV-18" for the covers: the code of the task they are the cover of."""
    for issue in Issue.issue_objects.filter(id__in=ids, parent__isnull=False).select_related("parent__project"):
        yield str(issue.id), f"{issue.parent.project.identifier}-{issue.parent.sequence_id}"


def sort_key(entry):
    return (
        entry["day"],
        STATE_ORDER[entry["state"]],
        PRIORITY_ORDER.get(entry["priority"], 9),
        entry["title"].lower(),
    )


def closed_by_others(workspace, person):
    """{task id: the first name of who moved the task on, the last time the person's part was finished, when it was
    someone else}: on the card "Chiusa da Davide" and not "Hai finito"."""
    latest = {}
    for issue_id, by, first, display in (
        PartDone.objects.filter(member=person, issue__workspace=workspace)
        .order_by("created_at")
        .values_list("issue_id", "created_by_id", "created_by__first_name", "created_by__display_name")
    ):
        latest[issue_id] = (first or display) if by and by != person.id else None
    return {issue_id: name for issue_id, name in latest.items() if name}


def finished_parts(workspace, person):
    """{task id: the day (in Rome) the person last finished their part of it}, without the tasks that came back to
    them since: those are to do again, as in the Elenco (riprova breve dell'11 novembre, segnalazione 2: a task back
    in Script stayed "fatta" in the Calendar and on the Board of Il tuo lavoro)."""
    latest = {}
    for part in (
        PartDone.objects.filter(member=person, issue__workspace=workspace)
        .select_related("from_state", "to_state", "issue__state")
        .order_by("created_at")
    ):
        latest[part.issue_id] = part
    return {
        issue_id: part.created_at.astimezone(ROME).date() for issue_id, part in latest.items() if not came_back(part)
    }


def your_work_calendar(workspace, viewer, person, first, last, which, day=None, only=None):
    """The days from `first` to `last` of Il tuo lavoro of `person`, with what `viewer` can see.

    A task is there once. Finished today: done, in "Fatte oggi" of the Home until tomorrow. Otherwise the
    person's turn (late in red), then on the way (a later phase is theirs: it stays on the way even if they did
    a part before), then done: with Consegna on the day they finished their part, with Pubblicazione on its
    publication day. `only`: the tasks left by Plane's "Filtri", when chosen."""
    day = day or today()
    visible = visible_tasks(workspace, viewer)
    seen = set(str(i) for i in visible.values_list("id", flat=True))
    if only is not None:
        seen &= only
    finished = finished_parts(workspace, person)
    finished_today = {str(issue_id) for issue_id, when in finished.items() if when == day}
    entries, taken = [], set()

    def add(row, state, where):
        if row["id"] in taken or row["id"] not in seen or where is None:
            return
        taken.add(row["id"])
        if first.isoformat() <= where <= last.isoformat():
            entries.append({**row, "day": where, "state": state})

    done_ids = list(finished)
    done = Rows(visible.filter(id__in=done_ids), viewer, day)
    done_by_id = {}
    for issue in done.issues:
        row = done.row(issue, DONE)
        row["done_on"] = finished[issue.id].isoformat()
        done_by_id[row["id"]] = row
    for task_id in finished_today:
        if task_id in done_by_id:
            row = done_by_id[task_id]
            add(row, DONE, row["done_on"] if which == DELIVERY else row["published"])
    mine = [row for row in person_rows(workspace, person, day, with_pass=viewer == person) if row["id"] in seen]
    for row in mine:
        add(row, LATE if row["late"] else TODO, place(row, which))
    coming = coming_rows(workspace, person, day, [row["id"] for row in mine])
    shown_coming = [row for row in coming if row["id"] not in taken and row["id"] in seen]
    before_you(shown_coming, day)
    for row in shown_coming:
        add(row, COMING, place(row, which))
    for row in done_by_id.values():
        add(row, DONE, row["done_on"] if which == DELIVERY else row["published"])
    return {
        "today": day.isoformat(),
        "which": which,
        "editable": viewer == person,
        "entries": sorted(entries, key=sort_key),
    }


def sfera_calendar(workspace, viewer, first, last, which, day=None, only=None):
    """The Calendar of the Sfera di cristallo (pezzo 4): the calendar of the releases, every task of every project the
    person sees, with the same colors as the calendar of the project. `only`: the tasks left by Plane's "Filtri"."""
    return project_calendar(workspace, viewer, None, first, last, which, day, only)


def project_calendar(workspace, viewer, project_id, first, last, which, day=None, only=None):
    """The days from `first` to `last` of the calendar of a project: its tasks with that date, without the
    cancelled ones. Closed in Fatto: done (green); the date passed and not closed: late (red). `only`: the tasks
    left by Plane's "Filtri", when chosen."""
    day = day or today()
    tasks = visible_tasks(workspace, viewer).exclude(state__group="cancelled")
    if project_id is not None:
        tasks = tasks.filter(project_id=project_id)
    if only is not None:
        tasks = tasks.filter(id__in=only)
    if which == DELIVERY:
        tasks = tasks.filter(target_date__gte=first, target_date__lte=last)
    else:
        tasks = tasks.filter(
            id__in=TaskDate.objects.filter(kind=PUBLICATION, day__gte=first, day__lte=last).values("issue_id")
        )
    rows = Rows(tasks.exclude(state__group="triage"), viewer, day)
    entries = []
    for issue in rows.issues:
        row = rows.row(issue, "")
        where = place(row, which)
        if where is None:
            continue
        if issue.state.group in CLOSED_GROUPS:
            state = DONE
        else:
            state = LATE if where < day.isoformat() else TODO
        entries.append({**row, "day": where, "state": state})
    return {"today": day.isoformat(), "which": which, "entries": sorted(entries, key=sort_key)}

