# Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Il tuo lavoro, list view (screen 3, compito 03, pezzo 2): every task where the person has a part, by week of
delivery, then what they finished this month."""

from datetime import timedelta

from plane.atlante.my_work import MONTHS, coming_rows, done_count, done_rows, person_rows, shown_monday, visible_tasks
from plane.atlante.phases import to_whom, today

GROUPS = (
    ("ritardo", "In ritardo"),
    ("settimana", "Questa settimana"),
    ("prossima", "Prossima settimana"),
    ("avanti", "Più avanti"),
    ("senza", "Senza consegna"),
)


def month_start(day):
    return day.replace(day=1)


def next_month(day):
    return (day.replace(day=28) + timedelta(days=4)).replace(day=1)


def week_group(row, day):
    if not row["due"]:
        return "senza"
    # The late ones apart, not inside "Questa settimana" (Rick's test of 1 November)
    if row["due"] < day.isoformat() and row.get("part") != "arrivo":
        return "ritardo"
    # On Saturday and Sunday "questa settimana" is the one starting on Monday, as in the Home.
    sunday = shown_monday(day) + timedelta(days=6)
    if row["due"] <= sunday.isoformat():
        return "settimana"
    if row["due"] <= (sunday + timedelta(days=7)).isoformat():
        return "prossima"
    return "avanti"


def your_work_payload(workspace, viewer, person, day=None, only=None):
    """The rows of `person` that `viewer` can see. Only the person themselves gets the "ho finito" circle.
    `only`: the tasks left by Plane's "Filtri" (pezzo 3), when chosen."""
    day = day or today()
    visible = set(str(i) for i in visible_tasks(workspace, viewer).values_list("id", flat=True))
    seen = visible & only if only is not None else visible
    mine = [row for row in person_rows(workspace, person, day, with_pass=viewer == person) if row["id"] in seen]
    coming = [row for row in coming_rows(workspace, person, day, [row["id"] for row in mine]) if row["id"] in seen]
    start = month_start(day)
    before = month_start(start - timedelta(days=1))
    done = [row for row in done_rows(workspace, person, day, start) if row["id"] in seen]
    rows = [{**row, "group": week_group(row, day)} for row in mine + coming]
    return {
        "today": day.isoformat(),
        "person_id": str(person.id),
        "groups": [{"key": key, "label": label} for key, label in GROUPS],
        "rows": rows,
        "done": {
            "label": f"Fatte {to_whom(MONTHS[start.month - 1])}",
            # Only the tasks the viewer sees (security reviewer, fine 0.5, point 5): a guest looking at a
            # colleague's work does not learn how much she finished elsewhere.
            "count": done_count(workspace, person, start, next_month(start), visible),
            "previous_label": f"a {MONTHS[before.month - 1]}",
            "previous_count": done_count(workspace, person, before, start, visible),
            "rows": done,
        },
    }
