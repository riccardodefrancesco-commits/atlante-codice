# Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Assaggio C (release 0.4): an automatic rule written once and valid for many projects together
(docs/specifica/05-automazioni.md, sections 8 and 9, "una regola, tanti progetti"). In Asana Zeta3 has the
same rule copied in 19 projects; here a rule has a scope, and a new project in the scope follows it at once.

Until version 1 the rules are written by us, here (validation of version 1: the rules anyone can create
come after). Every rule says:
- its name and the recipe of the specification it comes from;
- its scope: which projects it is valid for;
- when it runs: every working morning, with Atlante's other jobs;
- what it does: notices in the inbox and a line in the task history, written by the "Atlante" automation
  with the name of the rule.
Every action is in RuleRun, the register: what, on which task, which morning. A rule never does the same
thing twice; `python manage.py atlante_regole --prova` shows what it would do, without doing it.
"""

from dataclasses import dataclass
from datetime import timedelta

from django.db import transaction

from plane.atlante.models import ProjectTemplate, RuleRun
from plane.atlante.phases import (
    _notify,
    _record,
    _state_name,
    people_names,
    phase_of,
    responsible,
    to_whom,
    today,
    with_article,
)
from plane.atlante.working_days import add_working_days, is_working_day
from plane.db.models import Issue, IssueAssignee

CLOSED_GROUPS = ("completed", "cancelled")


@dataclass(frozen=True)
class Action:
    """One thing a rule does on one task: who receives the notice and what it says."""

    rule: str
    issue: Issue
    kind: str
    key: str
    receivers: tuple
    notice: str  # short, after "Atlante ti ricorda:" in the inbox: "consegna il 28 ottobre 2026"
    text: str  # the line in the task history


class DeadlinesRule:
    """Recipe 10, "Scadenze": one working day before the delivery date the people working on the task get a
    reminder; on the first working day after it, if the task is still open, who executes is told it is late (only
    who executes: the responsible sees the late tasks in the Home; Rick, 28 October)."""

    key = "scadenze"
    name = "Scadenze"
    recipe = 10
    scope_text = "tutti i progetti con un modello"
    when_text = "ogni mattina dei giorni lavorativi"
    what_text = (
        "un giorno lavorativo prima della consegna avvisa chi ci lavora (o il responsabile, se non c'è nessuno); "
        "il primo giorno lavorativo dopo, se la task è ancora aperta, avvisa chi esegue che è in ritardo"
    )

    def projects(self):
        """The scope: every project that follows a template, in every workspace, if not archived."""
        return ProjectTemplate.objects.filter(project__archived_at__isnull=True, project__deleted_at__isnull=True)

    def tasks(self, due_days):
        project_ids = self.projects().values_list("project_id", flat=True)
        return (
            Issue.issue_objects.filter(project_id__in=project_ids, target_date__in=due_days)
            .exclude(state__group__in=CLOSED_GROUPS)
            .select_related("project", "state")
        )

    def actions(self, day):
        """What the rule does on the morning of `day` (a working day). A delivery on a day off counts with
        the working days around it: on Friday the reminder covers Saturday, Sunday and Monday; on Monday
        the deliveries of the weekend are late."""
        tomorrow, yesterday = add_working_days(day, 1), add_working_days(day, -1)
        soon = [day + timedelta(days=n) for n in range(1, (tomorrow - day).days + 1)]
        passed = [yesterday + timedelta(days=n) for n in range((day - yesterday).days)]
        for issue in self.tasks([*soon, *passed]):
            _, phase = phase_of(issue.state_id)
            if phase is not None and phase.back is not None:
                continue  # waiting for the client: the 15 days have their own reminders
            due = issue.target_date
            name = f"{issue.project.identifier}-{issue.sequence_id}"
            member, _ = responsible(issue)
            if due > day:
                doers = tuple(IssueAssignee.objects.filter(issue=issue).values_list("assignee_id", flat=True))
                receivers = doers or ((member,) if member else ())
                if not receivers:
                    continue
                yield Action(
                    self.key,
                    issue,
                    "prima",
                    due.isoformat(),
                    receivers,
                    f"consegna {with_article('il', due)}",
                    f"Regola «{self.name}» ({self.scope_text}): la consegna di {name} è {with_article('il', due)} e "
                    f"oggi è l'ultimo giorno lavorativo prima. Avviso {to_whom(people_names(receivers))}.",
                )
            else:
                # In ritardo: once, the first working day after the delivery, to who executes now; not to the
                # responsible, who sees the late tasks in the Home (Rick, 28 October).
                doers = tuple(IssueAssignee.objects.filter(issue=issue).values_list("assignee_id", flat=True))
                if not doers:
                    continue
                yield Action(
                    self.key,
                    issue,
                    "dopo",
                    due.isoformat(),
                    doers,
                    f"la consegna {with_article('del', due)} è passata",
                    f"Regola «{self.name}» ({self.scope_text}): la consegna di {name} era {with_article('il', due)} e "
                    f"la task è ancora aperta. Avviso {to_whom(people_names(doers))}.",
                )


RULES = (DeadlinesRule(),)


def planned(day=None):
    """What the rules would do on the morning of `day`, without doing it. Nothing on days off."""
    day = day or today()
    if not is_working_day(day):
        return []
    done = set(RuleRun.objects.values_list("rule", "issue_id", "kind", "key"))
    return [
        action
        for rule in RULES
        for action in rule.actions(day)
        if (action.rule, action.issue.id, action.kind, action.key) not in done
    ]


def daily(day=None):
    """Every working morning: the rules act, and the register keeps what they did. Returns the actions."""
    day = day or today()
    actions = planned(day)
    for action in actions:
        with transaction.atomic():
            RuleRun.objects.create(
                rule=action.rule,
                issue=action.issue,
                kind=action.kind,
                key=action.key,
                day=day,
                detail=action.text,
            )
            state_name = _state_name(action.issue)
            _record(action.issue, state_name, action.text)
            # In ritardo keeps the delivery (the page writes "in ritardo da ieri"), the reminders their words.
            late = action.kind == "dopo"
            field, value = ("atlante_late", action.key) if late else ("atlante_rule", action.notice)
            _notify(action.issue, list(action.receivers), field, value, action.text)
    return actions
