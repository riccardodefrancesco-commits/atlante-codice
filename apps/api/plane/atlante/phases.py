# Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""The phase rules (request 34) and the urgency (section 9 of the specification).

- When a task enters a phase, the phase's role picks the executor (Plane's assignees) and the
  delivery date, "Consegna" (Plane's target date). Nobody in the role: the task has no executor,
  it is "Da assegnare" and the people of the phase before do not keep it.
- The urgency days start the day someone is assigned, by a rule or by hand, in every project:
  Urgente 1, Prioritario 3, Standard 7, In blocco 10 working days. Changing the urgency counts
  again from that day.
- While the client's materials are missing (article 5.4, materials.py) those days do not run: the
  delivery date waits, and counts from the day the materials arrive.

The rules find the phase through PhaseBinding, so the name, color, group and order of the state
never matter. Every entry goes to PhaseEntry; what a rule did goes to the task history with the
"Atlante" automation as the author.
"""

import uuid
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import date, timedelta
from zoneinfo import ZoneInfo

from crum import get_current_user
from django.db import transaction
from django.db.models import Max
from django.utils import timezone

from plane.atlante.models import (
    ClientApproval,
    ClientMaterials,
    InternalReview,
    PhaseBinding,
    PhaseEntry,
    ProjectRole,
    ProjectTemplate,
    TaskAssignment,
    TaskDate,
    TaskRole,
    TaskType,
)
from plane.atlante.project_templates import (
    DATE_PHRASES,
    FIXER,
    RESPONSIBLE,
    RESPONSIBLE_ROLE,
    ROLE_CHOSEN_IN,
    ROLES,
    TEMPLATES,
    URGENCY,
)
from plane.atlante.working_days import add_working_days
from plane.db.models import Issue, IssueActivity, IssueAssignee, ProjectMember, State, User

ROME = ZoneInfo("Europe/Rome")
MONTHS = (
    "gennaio",
    "febbraio",
    "marzo",
    "aprile",
    "maggio",
    "giugno",
    "luglio",
    "agosto",
    "settembre",
    "ottobre",
    "novembre",
    "dicembre",
)
# The author of the automatic lines in the history. ".invalid" is a reserved domain: no mail goes there.
AUTOMATION_EMAIL = "automazioni@atlante.invalid"
TEAM_ROLE = 15  # project members and admins; guests never do the work
SEQUENCE_START, SEQUENCE_STEP = 15000, 10000
# Only while invented data are prepared (atlante_dati_collaudo): the day the rules count from.
_PREPARED_DAY = ContextVar("atlante_prepared_day", default=None)


def today():
    return _PREPARED_DAY.get() or timezone.localtime(timezone.now(), ROME).date()


# A copy made with "Duplica" is born without dates: the first phase gives it no delivery (pezzo 8).
_WITHOUT_DATES = ContextVar("atlante_born_without_dates", default=False)


@contextmanager
def born_without_dates():
    token = _WITHOUT_DATES.set(True)
    try:
        yield
    finally:
        _WITHOUT_DATES.reset(token)


@contextmanager
def as_on(day):
    """The rules run as if today were `day`: invented data with their history in the past."""
    token = _PREPARED_DAY.set(day)
    try:
        yield
    finally:
        _PREPARED_DAY.reset(token)


def italian_date(day):
    return f"{day.day} {MONTHS[day.month - 1]} {day.year}"


# The article in front of a date. Italian elides it before a number read with a vowel first: 8 (otto) and 11
# (undici). The 1 stays "il 1", read "il primo".
ELIDED_ARTICLES = {"il": "l'", "Il": "L'", "dal": "dall'", "al": "all'", "del": "dell'"}
VOWEL_DAYS = (8, 11)


def with_article(article, day):
    """ "il 12 novembre 2026", "l'11 novembre 2026", "dall'8 novembre 2026", "all'11 novembre 2026": the one place
    the server chooses the article of a date (riprova breve dell'11 novembre, segnalazione 1: "il 11", "dal 8").
    The interface does the same with `dateArticle` in apps/web/atlante/text.ts."""
    if day.day in VOWEL_DAYS:
        return f"{ELIDED_ARTICLES[article]}{italian_date(day)}"
    return f"{article} {italian_date(day)}"


def working_days(n):
    return "1 giorno lavorativo" if n == 1 else f"{n} giorni lavorativi"


def calendar_days(n):
    return "1 giorno di calendario" if n == 1 else f"{n} giorni di calendario"


def person_name(user):
    full = f"{user.first_name} {user.last_name}".strip()
    return full or user.display_name or user.email


def automation_user():
    """The "Atlante" bot: it cannot sign in (inactive, no password) and is nobody's colleague."""
    user = User.objects.filter(email=AUTOMATION_EMAIL).first()
    if user is None:
        user = User(
            email=AUTOMATION_EMAIL,
            username="atlante-automazioni",
            first_name="Atlante",
            display_name="Atlante",
            is_bot=True,
            bot_type="atlante",
            is_active=False,
        )
        user.set_unusable_password()
        user.save()
    return user


# Applying a template to a project


def _free_name(project, name):
    candidate, number = name, 2
    while State.all_state_objects.filter(project=project, name__iexact=candidate, deleted_at__isnull=True).exists():
        candidate, number = f"{name} {number}", number + 1
    return candidate


def apply_template(project, key):
    """Gives the project the phases of a template. Nothing is deleted:
    - a phase already bound keeps its state as the admins left it;
    - an unbound state with the same name, or of the same group and without tasks, is reused;
    - otherwise a new state is created.
    The other states stay as they are, without rules.
    A template that got new phases (the two OKs of the Brand, 10 November): applied again, the new phases go
    right after the phase before them, and the order the admins gave to the others stays."""
    template = TEMPLATES[key]
    with transaction.atomic():
        ProjectTemplate.objects.update_or_create(project=project, defaults={"template": key})
        PhaseBinding.objects.filter(project=project).exclude(template=key).delete()  # only the links
        bound = {
            binding.phase: binding
            for binding in PhaseBinding.objects.filter(project=project, state__deleted_at__isnull=True)
        }
        PhaseBinding.objects.filter(project=project).exclude(pk__in=[b.pk for b in bound.values()]).delete()
        states = list(State.objects.filter(project=project).order_by("sequence"))
        used = {binding.state_id for binding in bound.values()}
        with_tasks = set(Issue.all_objects.filter(project=project).values_list("state_id", flat=True).distinct())
        default_state = None
        of_phase = {phase_key: binding.state for phase_key, binding in bound.items()}
        grown = bool(bound)
        for index, phase in enumerate(template.phases):
            if phase.key in bound:
                continue
            same_name = [s for s in states if s.id not in used and s.name.casefold() == phase.name.casefold()]
            same_group = [s for s in states if s.id not in used and s.group == phase.group and s.id not in with_tasks]
            sequence = SEQUENCE_START + index * SEQUENCE_STEP
            if same_name:
                state = same_name[0]
            elif same_group:
                state = same_group[0]
                state.name = _free_name(project, phase.name) if state.name != phase.name else phase.name
                state.color = phase.color
                state.save()
            else:
                state = State.objects.create(
                    project=project,
                    workspace=project.workspace,
                    name=_free_name(project, phase.name),
                    color=phase.color,
                    group=phase.group,
                )
            if grown and index > 0 and template.phases[index - 1].key in of_phase:
                sequence = _sequence_after(project, of_phase[template.phases[index - 1].key], state)
            # The order of the template; save() would always put a new state at the end.
            State.objects.filter(pk=state.pk).update(sequence=sequence)
            state.sequence = sequence
            of_phase[phase.key] = state
            used.add(state.id)
            PhaseBinding.objects.create(state=state, project=project, template=key, phase=phase.key)
            if phase.default:
                default_state = state
        if default_state is not None:
            State.objects.filter(project=project).exclude(pk=default_state.pk).update(default=False)
            State.objects.filter(pk=default_state.pk).update(default=True)


def _sequence_after(project, before, new):
    """The place right after the state `before`, in front of the state that follows it now."""
    following = (
        State.objects.filter(project=project, sequence__gt=before.sequence)
        .exclude(pk=new.pk)
        .order_by("sequence")
        .values_list("sequence", flat=True)
        .first()
    )
    return (before.sequence + following) / 2 if following is not None else before.sequence + SEQUENCE_STEP


# Who and when


def responsible(issue):
    """(member id, "task" | "project" | None): the person chosen on the task, otherwise the project's account."""
    chosen = TaskRole.objects.filter(issue=issue, role=RESPONSIBLE).values_list("member_id", flat=True).first()
    if chosen:
        return chosen, "task"
    account = (
        ProjectRole.objects.filter(project_id=issue.project_id, role=RESPONSIBLE_ROLE)
        .order_by("created_at")
        .values_list("member_id", flat=True)
        .first()
    )
    return (account, "project") if account else (None, None)


def people_in_role(issue, role):
    """(member ids, "task" | "project"): the people chosen on the task for the role, otherwise the project's."""
    if role == RESPONSIBLE:
        member, source = responsible(issue)
        return ([member] if member else []), source
    chosen = list(
        TaskRole.objects.filter(issue=issue, role=role).order_by("created_at").values_list("member_id", flat=True)
    )
    if chosen:
        return chosen, "task"
    return (
        list(
            ProjectRole.objects.filter(project_id=issue.project_id, role=role)
            .order_by("created_at")
            .values_list("member_id", flat=True)
        ),
        "project",
    )


def team_members(project_id, ids):
    """Only active members of the project, never guests, in the given order (ids as given)."""
    active = {
        str(member_id)
        for member_id in ProjectMember.objects.filter(
            project_id=project_id, member_id__in=ids, is_active=True, role__gte=TEAM_ROLE
        ).values_list("member_id", flat=True)
    }
    return [member_id for member_id in ids if str(member_id) in active]


def _template_phase(issue, key):
    key_template = ProjectTemplate.objects.filter(project_id=issue.project_id).values_list("template", flat=True).first()
    template = TEMPLATES.get(key_template)
    return template.phase(key) if template and key else None


def back_phase(issue):
    """The key of the phase the work came from into the open internal review, or ""."""
    review = InternalReview.objects.filter(issue=issue, closed_at__isnull=True).only("back_phase").first()
    return review.back_phase if review else ""


def fixers(issue, phase_key):
    """(member ids, sentence) of who corrects: the people of the phase the work came from (the editor for a
    video, the graphic designer for a post); if its role is empty now, who did the work in that phase last
    time; otherwise the responsible person."""
    phase = _template_phase(issue, phase_key)
    if phase is not None and phase.executor != FIXER:
        ids, why = _executors(issue, phase)
        if ids:
            return ids, f"chi corregge: {why}"
    if phase_key:
        entry = (
            PhaseEntry.objects.filter(issue=issue, phase=phase_key)
            .exclude(executor_ids=[])
            .order_by("-created_at")
            .values_list("executor_ids", flat=True)
            .first()
        )
        # The entry keeps the ids as text, the executors of a task are UUIDs: the same kind here, or the person
        # who already has the task would look new ("Tocca a te", "è passato da Dora a Dora"; test of 10 November).
        ids = team_members(issue.project_id, _as_ids(entry or []))
        if ids:
            return ids, f"chi corregge: chi ha lavorato nella fase {phase.name if phase else phase_key}"
    member, _ = responsible(issue)
    return ([member], "chi corregge: il responsabile della task") if member else ([], "")


def _as_ids(values):
    """Member ids as UUIDs, whatever they were kept as; what is not an id is left out."""
    ids = []
    for value in values:
        try:
            ids.append(value if isinstance(value, uuid.UUID) else uuid.UUID(str(value)))
        except ValueError:
            continue
    return ids


def _executors(issue, phase):
    """(member ids, sentence about where they come from): the people of the phase's role, otherwise
    of its fallback role; an empty list when there is nobody. In "Revisione interna", who corrects."""
    if phase.executor == FIXER:
        return fixers(issue, back_phase(issue))
    ids, why = _role_executors(issue, phase)
    if phase.also:
        # The second role of the phase works at the same time (the site's copy in "Design e copy").
        extra, source = people_in_role(issue, phase.also)
        extra = [member for member in team_members(issue.project_id, extra) if member not in ids]
        if extra:
            also = "scelto sulla task" if source == "task" else f"ruolo {ROLES.get(phase.also, phase.also)} del progetto"
            ids, why = ids + extra, f"{why}; insieme, {also}" if why else also
    return ids, why


def _role_executors(issue, phase):
    for role in (phase.executor, phase.fallback):
        if role is None:
            continue
        ids, source = people_in_role(issue, role)
        ids = team_members(issue.project_id, ids)
        if not ids:
            continue
        if role == RESPONSIBLE:
            why = "il responsabile della task"
            if role != phase.executor:
                why += f": nessuno nel ruolo {ROLES.get(phase.executor, phase.executor)}"
        else:
            why = "scelto sulla task" if source == "task" else f"ruolo {ROLES.get(role, role)} del progetto"
        return ids, why
    return [], ""


def to_whom(name):
    """ "a Giulia", "ad Alessandra", "ad aprile": "ad" when the name begins with an "a", as in "Passa ad
    Approvazione cliente" (test of 10 November)."""
    return f"{'ad' if str(name)[:1].lower() == 'a' else 'a'} {name}"


def people_names(ids):
    people = {str(user.id): person_name(user) for user in User.objects.filter(id__in=ids)}
    return ", ".join(people[str(member_id)] for member_id in ids if str(member_id) in people)


def urgency_of(issue):
    """(name, working days) of the task's urgency."""
    return URGENCY.get(issue.priority or "none", URGENCY["none"])


def _urgency(issue, assigned_on):
    """(date, sentence); the date is None for a task without urgency: its delivery date is set by hand."""
    name, days = urgency_of(issue)
    if days is None:
        return None, "la task non ha urgenza"
    return add_working_days(assigned_on, days), f"{name}: {working_days(days)} dall'assegnazione"


# Deadline rules that count from the day someone is assigned: they wait while nobody is.
WAITING = ("urgenza", "lavorativi")
# Outside a template phase the urgency sets the delivery date, but not for closed tasks.
URGENCY_RULE = ("urgenza",)
CLOSED_GROUPS = ("completed", "cancelled")


def _deadline(issue, rule, start):
    """(date, sentence) for a deadline rule. start: the day of the assignment for the rules that
    wait for it, otherwise the day the task entered the phase."""
    kind = rule[0]
    if kind == "urgenza":
        due, why = _urgency(issue, start)
        return _before_publication(issue, due, why) if rule[1:] == ("prima_pubblicazione",) else (due, why)
    if kind == "padre":
        parent = Issue.all_objects.filter(pk=issue.parent_id).values_list("target_date", flat=True).first()
        if parent:
            return parent, "la consegna del video"
        deadline, why = _urgency(issue, start)
        return deadline, f"il video non ha ancora una consegna, {why}" if deadline else why
    if kind == "lavorativi":
        return add_working_days(start, rule[1]), f"{working_days(rule[1])} dall'assegnazione"
    if kind == "calendario":
        return start + timedelta(days=rule[1]), f"{calendar_days(rule[1])} per il cliente"
    _, date_kind, offset = rule
    label = DATE_PHRASES[date_kind]
    day = TaskDate.objects.filter(issue=issue, kind=date_kind).values_list("day", flat=True).first()
    if day is None:
        deadline, why = _urgency(issue, start)
        return deadline, f"manca la data {label} e {why}" if deadline is None else f"manca la data {label}, {why}"
    if offset:
        direction = "prima" if offset < 0 else "dopo"
        return add_working_days(day, offset), f"{working_days(abs(offset))} {direction} della data {label}"
    return day, f"la data {label}"


def _before_publication(issue, due, why):
    """The delivery at the latest the working day before the publication, when the task has one (the post's "In
    grafica", the video's "In montaggio"); the sentence says why the day moved."""
    published = TaskDate.objects.filter(issue=issue, kind="pubblicazione").values_list("day", flat=True).first()
    if due is None or published is None:
        return due, why
    latest = add_working_days(published, -1)
    if due <= latest:
        return due, why
    when = with_article("del", published)
    return latest, f"{why}, ma al più tardi il giorno lavorativo prima della pubblicazione {when}"


def describe_rule(rule):
    """The deadline rule in words, for the settings page."""
    if rule is None:
        return "Non cambia"
    kind = rule[0]
    if kind == "urgenza":
        if rule[1:] == ("prima_pubblicazione",):
            return "Dall'urgenza, al più tardi il giorno lavorativo prima della pubblicazione"
        return "Dall'urgenza, in giorni lavorativi dall'assegnazione"
    if kind == "lavorativi":
        return f"{working_days(rule[1])} dall'assegnazione"
    if kind == "calendario":
        return f"{calendar_days(rule[1])} per il cliente"
    if kind == "padre":
        return "La consegna del video"
    _, date_kind, offset = rule
    label = DATE_PHRASES[date_kind]
    if offset:
        direction = "prima" if offset < 0 else "dopo"
        return f"{working_days(abs(offset))} {direction} della data {label}"
    return f"La data {label}"


def describe_executor(phase):
    if phase.executor is None:
        return "Non cambia"
    if phase.executor == FIXER:
        return "Chi corregge; guardano i revisori"
    name = "Responsabile della task" if phase.executor == RESPONSIBLE else ROLES.get(phase.executor, phase.executor)
    if phase.also:
        name += f" e {ROLES.get(phase.also, phase.also)}"
    if phase.fallback == RESPONSIBLE:
        name += ", altrimenti il responsabile"
    return name


def _current_executors(issue):
    return list(IssueAssignee.objects.filter(issue=issue).values_list("assignee_id", flat=True))


def _set_executors(issue, ids):
    """Returns True if the executors changed. An empty list leaves the task without executor."""
    if set(_current_executors(issue)) == set(ids):
        return False
    # As Plane does when assignees change: the old rows are soft deleted, the new ones created.
    IssueAssignee.objects.filter(issue=issue).delete()
    user = get_current_user()
    author = user.id if user is not None and not user.is_anonymous else issue.created_by_id
    IssueAssignee.objects.bulk_create(
        [
            IssueAssignee(
                assignee_id=member_id,
                issue=issue,
                project_id=issue.project_id,
                workspace_id=issue.workspace_id,
                created_by_id=author,
                updated_by_id=author,
            )
            for member_id in ids
        ],
        batch_size=10,
        ignore_conflicts=True,
    )
    return True


def _set_deadline(issue, day):
    Issue.all_objects.filter(pk=issue.pk).update(target_date=day, updated_at=timezone.now())
    issue.target_date = day


# A line that tells a consequence of a change of phase made from Plane's own ways (board, menu Fase): Plane writes
# its "ha impostato la fase su X" a moment later, from its worker, and the consequence would come before the move
# in the history. Marked like this, with the phase, it takes its place right after Plane's line when that is
# written (closing.lines_after_the_move; test of 10 November).
AFTER_THE_MOVE = "dopo_la_fase"


def _after_the_move(issue, after_move):
    return {"old_value": AFTER_THE_MOVE, "new_identifier": issue.state_id} if after_move else {}


def _record(issue, state_name, text, after_move=False, actor=None):
    """A line of the phase in the Storico; by the automation, or by `actor` when a person did it (security
    reviewer, fine 0.5, point 7: who sent to the client, recorded the answer or the materials)."""
    IssueActivity.objects.create(
        issue=issue,
        project_id=issue.project_id,
        workspace_id=issue.workspace_id,
        actor=actor or automation_user(),
        verb="updated",
        field="atlante_phase",
        new_value=state_name,
        comment=text,
        epoch=int(timezone.now().timestamp()),
        **_after_the_move(issue, after_move),
    )


def record_by_person(issue, actor, text, after_move=False):
    """A line in the task history written by a person: who changed a choice of the task, and to what."""
    IssueActivity.objects.create(
        issue=issue,
        project_id=issue.project_id,
        workspace_id=issue.workspace_id,
        actor=actor,
        verb="updated",
        field="atlante_task",
        comment=text,
        epoch=int(timezone.now().timestamp()),
        **_after_the_move(issue, after_move),
    )


def _notify(issue, receivers, field, state_name, text, extra=None):
    """Request 11: who comes next gets a notice in the inbox. Not the person who moved the task: they already know.
    The notices of Atlante, with their type and client, are made by notices.py."""
    from plane.atlante.notices import notify

    notify(issue, receivers, field, state_name, text, extra=extra)


def role_to_choose(issue, phase):
    """The role who has the phase still has to choose on the task: the editor in "Girato", until somebody is chosen
    (project_templates.ROLE_CHOSEN_IN). None in every other phase."""
    role = ROLE_CHOSEN_IN.get(phase.key) if phase is not None else None
    if role is None or TaskRole.objects.filter(issue=issue, role=role).exists():
        return None
    return role


def _tell_who_comes_next(issue, before, after, text, new_phase=False, waits=False, choose=None):
    """The new executors get the task; with nobody, the responsible person has a task to assign. With a new phase
    (`new_phase`) also who already had the task in the phase before is told: now there is something else to do
    ("Tocca a te: la task entra in una fase che è tua"; rules reviewer, 9 November, point 5). Never who made the
    move: notify() leaves them out. With `waits` the executors are told nothing now: in "Revisione interna" who
    corrects waits for the reviewers and hears only "Puoi correggere" or "nessuna correzione", whatever the way the
    task got there and whoever moved it (Rick, 10 November). With `choose`, a role of the task that who has the phase
    has to choose there, the notice says it instead of "Tocca a te"."""
    state_name = _state_name(issue)
    if after:
        if waits:
            return
        had = {str(member_id) for member_id in before}
        added = after if new_phase else [member_id for member_id in after if str(member_id) not in had]
        if choose:
            # "Scegli editor e urgenza" to who has the phase, the lead videomaker: as Asana's rule "Alert
            # assegnazione editor" (docs/proposta-bacheca-di-reparto.md). "Avvisa anche" comes with the 0.6.
            _notify(issue, added, "atlante_choose_role", state_name, text, extra={"old_value": choose})
        else:
            _notify(issue, added, "atlante_phase", state_name, text)
    else:
        member, _ = responsible(issue)
        _notify(issue, [member], "atlante_to_assign", state_name, text)


def phase_of(state_id):
    """(template, phase) of a state, or (None, None) for a state without a phase role."""
    binding = PhaseBinding.objects.filter(state_id=state_id).only("template", "phase").first()
    template = TEMPLATES.get(binding.template) if binding else None
    phase = template.phase(binding.phase) if template else None
    return (template, phase) if phase else (None, None)


def deadline_rule(issue):
    """The rule that sets the delivery date now: the phase's, or the urgency outside a template."""
    _, phase = phase_of(issue.state_id)
    if phase is not None:
        return phase.redo if phase.redo and _asked_to_redo(issue) else phase.deadline
    group = State.all_state_objects.filter(pk=issue.state_id).values_list("group", flat=True).first()
    return None if group in CLOSED_GROUPS else URGENCY_RULE


def is_to_assign(issue):
    """The task is in a phase whose role gives the work, and nobody has it: "Da assegnare"."""
    _, phase = phase_of(issue.state_id)
    return bool(phase and phase.executor) and not IssueAssignee.objects.filter(issue=issue).exists()


def materials_missing(issue):
    """The task waits for materials of the client: the days that count from the assignment do not run."""
    return ClientMaterials.objects.filter(issue=issue, arrived_on__isnull=True).exists()


MATERIALS_WAIT = "La consegna si calcola quando arrivano i materiali del cliente (articolo 5.4)."


def _assignment(issue):
    assignment, _ = TaskAssignment.objects.get_or_create(
        issue=issue, defaults={"assigned_on": None, "priority": issue.priority or ""}
    )
    return assignment


def _state_name(issue):
    return State.all_state_objects.filter(pk=issue.state_id).values_list("name", flat=True).first()


def _executor_sentence(before, after, phase_name, role, why):
    if not after:
        missing = (
            "Manca il responsabile"
            if role in (RESPONSIBLE, FIXER)
            else f"Nessuno nel ruolo {ROLES.get(role, role)}"
        )
        tail = " e chi ci lavorava prima non la tiene" if before else ""
        return f"{missing}: la task è da assegnare{tail}."
    names = people_names(after)
    if not before:
        return f"Esecutore: {names}, con la fase {phase_name} ({why})."
    if set(before) == set(after):
        return f"L'esecutore resta {names} con la fase {phase_name} ({why})."
    return f"L'esecutore è passato da {people_names(before)} {to_whom(names)} con la fase {phase_name} ({why})."


def default_urgency(validated_data):
    """A new task starts as Standard (Rick, 27 October) from every way it is created: the window "Nuova task", the
    "+" of a column or of a list, a day of the calendars, the API. Called by Plane's serializers before the task is
    made: the one place where the urgency is given when the request does not say it. "Nessuna urgenza" chosen on
    purpose stays (rules reviewer, 9 November, point 7)."""
    validated_data.setdefault("priority", "medium")


def enter_phase(issue, created=False):
    """The task has just entered its state, or was created. On creation what the person chose in the
    form (executor, delivery date) stays. Outside a template phase only the urgency counts."""
    from plane.atlante import reviews  # here: approvals and reviews use this module
    from plane.atlante.approvals import phase_entered

    template, phase = phase_of(issue.state_id)
    if created:
        _give_work_type(issue, template)
    phase_entered(issue, phase)
    previous = PhaseEntry.objects.filter(issue=issue).order_by("-created_at").values_list("phase", flat=True).first()
    reviews.phase_entered(issue, phase, previous)
    if phase is None:
        if created:
            _created_outside_template(issue)
        return None
    day, parts = today(), []
    assignment = _assignment(issue)
    before = _current_executors(issue)
    if phase.executor:
        if created and before:
            parts.append("Esecutore: scelto alla creazione.")
            after = before
        else:
            after, why = _executors(issue, phase)
            _set_executors(issue, after)
            parts.append(_executor_sentence(before, after, _state_name(issue), phase.executor, why))
            # In "Revisione interna" who corrects waits for the reviewers: "Puoi correggere" tells them when.
            _tell_who_comes_next(
                issue,
                before,
                after,
                parts[-1],
                new_phase=True,
                waits=phase.executor == FIXER,
                choose=role_to_choose(issue, phase),
            )
        assignment.assigned_on = day if after else None
    elif created and before:
        assignment.assigned_on = day
    rule = deadline_rule(issue)
    if rule and created and _WITHOUT_DATES.get():
        # A copy: the dates are not copied and the delivery is not counted from today. It comes with the usual
        # rules: the date of the phase, a new urgency, the next phase.
        parts.append("Senza consegna: è una copia, le date si rifanno.")
    elif rule:
        waiting = rule[0] in WAITING
        if created and issue.target_date:
            parts.append("Consegna: scelta alla creazione.")
        elif waiting and assignment.assigned_on is None:
            _set_deadline(issue, None)
            parts.append("La consegna si calcola quando qualcuno viene assegnato.")
        elif waiting and materials_missing(issue):
            _set_deadline(issue, None)
            parts.append(MATERIALS_WAIT)
        else:
            due, why = _deadline(issue, rule, assignment.assigned_on if waiting else day)
            if rule is not phase.deadline:
                why += ", per rifare dopo le modifiche chieste dal cliente"
            if due is None:
                parts.append(f"Consegna: invariata, {why}.")
            else:
                _set_deadline(issue, due)
                parts.append(f"Consegna: {italian_date(due)} ({why}).")
                _after_publication(issue, due, parts)
    assignment.priority = issue.priority or ""
    assignment.save()
    entry = PhaseEntry.objects.create(
        issue=issue,
        state_id=issue.state_id,
        phase=phase.key,
        deadline=issue.target_date if phase.deadline else None,
        executor_ids=[str(member_id) for member_id in _current_executors(issue)],
        rule=" ".join(parts),
    )
    if parts:
        _record(issue, _state_name(issue), " ".join(parts))
    _covers_follow(issue)
    if created and template.cover_phase and issue.parent_id is None and work_type(issue) == template.work_type:
        create_cover(issue, template)
    return entry


def _asked_to_redo(issue):
    """The task is back in this phase because the client asked for changes ("Chiedi modifiche")."""
    last = ClientApproval.objects.filter(issue=issue).order_by("-created_at").first()
    return last is not None and last.status == ClientApproval.CHANGES and last.next_state_id == issue.state_id


def _after_publication(issue, due, parts):
    """The delivery of the phase falls after the Pubblicazione (Rick's test of 1 November, BTMS-1: delivery 10
    November, publication 5 November): written in the history and told to the responsible of the task, who decides
    whether to move the publication."""
    published = publication_of(issue)
    if published is None or due <= published:
        return
    text = f"La consegna ({italian_date(due)}) è dopo la Pubblicazione ({italian_date(published)})."
    parts.append(text)
    _notify(issue, [responsible(issue)[0]], "atlante_after_publication", italian_date(published), text)


def publication_of(issue):
    return TaskDate.objects.filter(issue=issue, kind="pubblicazione").values_list("day", flat=True).first()


def _day(value):
    """A date, also when Plane's serializer left the text "2026-11-20" on the task."""
    return date.fromisoformat(str(value)[:10]) if value else None


def after_publication_changed(issue, due_before, published_before):
    """The delivery or the Pubblicazione changed outside a new phase: by hand, with the urgency, in the dates of the
    task (Rick's test of the pezzo 5, BTMS-4). When the delivery now falls after the Pubblicazione, the history writes
    it and the responsible is told, as when a phase sets the delivery: if before it did not, or if the Pubblicazione
    itself moved. Only the delivery moved further, already after: nothing new (who executes is told it moved)."""
    due, before = _day(issue.target_date), _day(due_before)
    was_after = before is not None and published_before is not None and before > published_before
    if due is None or (was_after and publication_of(issue) == published_before):
        return
    parts = []
    _after_publication(issue, due, parts)
    if parts:
        _record(issue, _state_name(issue), " ".join(parts))


def work_type(issue):
    return TaskType.objects.filter(issue=issue).values_list("kind", flat=True).first()


def _give_work_type(issue, template):
    """A new task gets the kind of work of its template, if it has none yet."""
    if template is not None and not TaskType.objects.filter(issue=issue).exists():
        TaskType.objects.create(issue=issue, kind=template.work_type)


def create_cover(video, template):
    """Request 36: with a video, its cover. A sub-task of the video, in the cover phase, for the
    graphic designer of the project, with the names of the videomakers to ask for information."""
    binding = PhaseBinding.objects.filter(project_id=video.project_id, phase=template.cover_phase).first()
    if binding is None:
        return None
    videomakers = people_names(team_members(video.project_id, people_in_role(video, "videomaker")[0]))
    code = f"{video.project.identifier}-{video.sequence_id}"
    cover = Issue.objects.create(
        project_id=video.project_id,
        workspace_id=video.workspace_id,
        name=f"Copertina: {video.name}",
        parent=video,
        state_id=binding.state_id,
        priority=video.priority,
        description_html=(
            f"<p>Copertina del video {code}. Per le informazioni chiedi a chi fa le riprese: "
            f"{videomakers or 'il videomaker non è ancora scelto nel progetto'}.</p>"
        ),
    )
    TaskType.objects.create(issue=cover, kind="copertina")
    enter_phase(cover, created=True)
    _record(
        video, _state_name(video), f"Creata la task della copertina: {video.project.identifier}-{cover.sequence_id}."
    )
    return cover


def _covers_follow(video):
    """The covers still waiting for their graphics have the same delivery date as their video."""
    for cover in Issue.issue_objects.filter(parent=video):
        _, phase = phase_of(cover.state_id)
        if phase is not None and phase.deadline == ("padre",) and cover.target_date != video.target_date:
            if video.target_date is not None:
                _set_deadline(cover, video.target_date)
                _record(cover, _state_name(cover), f"Consegna: {italian_date(video.target_date)}, come il video.")


def _created_outside_template(issue):
    """A task created outside a template phase: if it already has an executor, its urgency days start today."""
    assignment = _assignment(issue)
    if _current_executors(issue):
        assignment.assigned_on = today()
        due, why = _deadline(issue, URGENCY_RULE, assignment.assigned_on)
        if not issue.target_date and deadline_rule(issue) and due is not None:
            _set_deadline(issue, due)
            _record(issue, _state_name(issue), f"Consegna: {italian_date(due)} ({why}).")
    assignment.priority = issue.priority or ""
    assignment.save()


def task_saved(issue):
    """After any change that is not a new phase: someone assigned to a task without executor starts
    the urgency days; a new urgency counts the delivery date again from the assignment."""
    assignment = _assignment(issue)
    executors = _current_executors(issue)
    rule = deadline_rule(issue)
    waiting = rule is not None and rule[0] in WAITING
    text = None
    if assignment.assigned_on is None and executors:
        assignment.assigned_on = today()
        counts = waiting and not materials_missing(issue)
        due, why = _deadline(issue, rule, assignment.assigned_on) if counts else (None, "")
        if due is not None:
            _set_deadline(issue, due)
            text = f"Esecutore: {people_names(executors)}. Consegna: {italian_date(due)} ({why})."
    elif assignment.assigned_on is not None and not executors:
        assignment.assigned_on = None
    if (issue.priority or "") != assignment.priority:
        assignment.priority = issue.priority or ""
        from_urgency = _counts_from_urgency(issue, rule)
        if from_urgency and assignment.assigned_on is None and executors:
            # A copy is born without dates (Duplica): the first new urgency counts from today.
            assignment.assigned_on = today()
        recount = assignment.assigned_on is not None and from_urgency
        if text is None and recount and not materials_missing(issue):
            due, why = _deadline(issue, rule, assignment.assigned_on)
            if due is not None and due != issue.target_date:
                _set_deadline(issue, due)
                text = f"Nuova urgenza. Consegna: {italian_date(due)} ({why})."
    assignment.save()
    _remember_who_works(issue, executors)
    if text:
        _record(issue, _state_name(issue), text)
        _covers_follow(issue)


def _counts_from_urgency(issue, rule):
    """The delivery of the phase comes from the urgency: its rule is the urgency, or a date of the task that is not
    there yet (a video in Script without the shooting day counts its urgency; rules reviewer, fine 0.5, point 3)."""
    if rule is None:
        return False
    if rule[0] == "urgenza":
        return True
    return rule[0] == "data" and not TaskDate.objects.filter(issue=issue, kind=rule[1]).exists()


def _remember_who_works(issue, executors):
    """Who has the task while it is in its phase, also when assigned by hand after the entry (a phase whose role is
    empty: "Da assegnare", then "Assegna" from the Home). The entry of the phase keeps them, so that in "Revisione
    interna" who did the work corrects it (decisions of 27 and 28 October; rules reviewer, 9 November, point 1).
    With nobody the entry keeps the last people: they are who worked there."""
    if not executors:
        return
    entry = PhaseEntry.objects.filter(issue=issue).order_by("-created_at").first()
    ids = [str(member_id) for member_id in executors]
    if entry is None or entry.state_id != issue.state_id or set(entry.executor_ids) == set(ids):
        return
    PhaseEntry.objects.filter(pk=entry.pk).update(executor_ids=ids)


def refresh_phase(issue, *, role=None, date_kind=None):
    """A choice on the task changed (the people of a role, a date): the rule of the current phase runs
    again if it uses that choice."""
    _, phase = phase_of(issue.state_id)
    if phase is None:
        return
    roles = (phase.executor, phase.fallback, phase.also, RESPONSIBLE)
    if phase.executor == FIXER:
        back = _template_phase(issue, back_phase(issue))
        roles += (back.executor, back.fallback) if back is not None else ()
    people = role is not None and phase.executor is not None and role in roles
    deadline = date_kind is not None and phase.deadline is not None and phase.deadline[:2] == ("data", date_kind)
    # A new publication date moves the delivery of a phase that must end before it.
    before_publication = (
        date_kind == "pubblicazione" and phase.deadline is not None and phase.deadline[1:] == ("prima_pubblicazione",)
    )
    parts = []
    if people:
        before = _current_executors(issue)
        after, why = _executors(issue, phase)
        if set(before) != set(after):
            _set_executors(issue, after)
            _remember_who_works(issue, after)
            parts.append(_executor_sentence(before, after, _state_name(issue), phase.executor, why))
            _tell_who_comes_next(issue, before, after, parts[-1])
            assignment = _assignment(issue)
            assignment.assigned_on = (assignment.assigned_on or today()) if after else None
            assignment.save()
            if phase.deadline and phase.deadline[0] in WAITING:
                if not after:
                    _set_deadline(issue, None)
                    parts.append("La consegna si calcola quando qualcuno viene assegnato.")
                elif not before and not materials_missing(issue):
                    due, why = _deadline(issue, phase.deadline, assignment.assigned_on)
                    if due is not None:
                        _set_deadline(issue, due)
                        parts.append(f"Consegna: {italian_date(due)} ({why}).")
    if deadline:
        entered = PhaseEntry.objects.filter(issue=issue, state_id=issue.state_id).aggregate(last=Max("created_at"))[
            "last"
        ]
        start = timezone.localtime(entered, ROME).date() if entered else today()
        due, why = _deadline(issue, phase.deadline, start)
        if due is not None and due != issue.target_date:
            _set_deadline(issue, due)
            parts.append(f"Consegna: {italian_date(due)} ({why}).")
    if before_publication and not parts:
        assignment = _assignment(issue)
        if assignment.assigned_on is not None and not materials_missing(issue):
            due, why = _deadline(issue, phase.deadline, assignment.assigned_on)
            if due is not None and due != issue.target_date:
                _set_deadline(issue, due)
                parts.append(f"Consegna: {italian_date(due)} ({why}).")
    if parts:
        _record(issue, _state_name(issue), "Aggiornato. " + " ".join(parts))
        _covers_follow(issue)
    if people or (role is not None and role == phase.reviewers):
        from plane.atlante.reviews import executors_changed  # here: reviews uses this module

        executors_changed(issue)
