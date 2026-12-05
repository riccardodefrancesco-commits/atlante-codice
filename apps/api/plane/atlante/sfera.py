# Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""The Sfera di cristallo and the Board of Il tuo lavoro (compito 03, pezzo 4; design-system/sorgenti/regole_sfera.py
of zeta3-progetti): the work of everybody, by moment. The columns are not the phases of a project, since every
template has its own: they are five moments, the same for everybody, plus Fatto. The moment of a phase comes from
its kind in the templates (project_templates.py)."""

from plane.atlante.models import PhaseBinding, ProjectRole
from plane.atlante.my_work import COORDINATES, PROJECT_MANAGER, person_kind
from plane.atlante.project_templates import RESPONSIBLE_ROLE, TEMPLATES
from plane.db.models import State

TO_START, WORKING, REVIEW, CLIENT, TO_PUBLISH, DONE = (
    "da_iniziare",
    "in_lavorazione",
    "revisione_interna",
    "dal_cliente",
    "da_pubblicare",
    "fatto",
)
MOMENTS = (TO_START, WORKING, REVIEW, CLIENT, TO_PUBLISH, DONE)
PUBLISH_PHASES = ("pubblicazione",)


def moment_of_phase(phase):
    """Da iniziare: "Da pianificare" and the first phase of every template. Revisione interna: the review of the
    team. Dal cliente: the phases that wait for the client's OK. Da pubblicare: Schedulato o pubblicato. In
    lavorazione: the others. Fatto: closed. Annullato: none, it is not shown."""
    if phase.group == "cancelled":
        return None
    if phase.group == "completed":
        return DONE
    if phase.group in ("backlog", "unstarted"):
        return TO_START
    if phase.reviewers:
        return REVIEW
    if phase.back:
        return CLIENT
    if phase.key in PUBLISH_PHASES:
        return TO_PUBLISH
    return WORKING


def moment_of_group(group):
    """A state outside a template: by Plane's group of the state."""
    return {
        "backlog": TO_START,
        "unstarted": TO_START,
        "started": WORKING,
        "completed": DONE,
        "triage": None,
        "cancelled": None,
    }.get(group, WORKING)


def moments_of_states(state_ids):
    """{state id: moment} for the given states."""
    result = {}
    for binding in PhaseBinding.objects.filter(state_id__in=state_ids):
        template = TEMPLATES.get(binding.template)
        phase = template.phase(binding.phase) if template else None
        if phase is not None:
            result[binding.state_id] = moment_of_phase(phase)
    for state_id, group in State.all_state_objects.filter(pk__in=state_ids).values_list("id", "group"):
        result.setdefault(state_id, moment_of_group(group))
    return result


# The Board by phase (compito 03, pezzo 9: "Produzione video") -------------------------------------------------------

# A phase made by hand in a project, outside its template: its column is named after it.
OWN_PHASE = "stato:"
HIDDEN_GROUPS = ("cancelled", "triage")


def _column_of(state, bound):
    """The column of a state: the phase of its template (the same column in every project that follows it), or the
    state itself, by its name, when the admins made it by hand."""
    template = TEMPLATES.get(bound[0]) if bound else None
    phase = template.phase(bound[1]) if template else None
    if phase is not None:
        return {"key": phase.key, "name": phase.name, "group": phase.group, "color": phase.color}
    name = " ".join((state["name"] or "").split())
    return {"key": f"{OWN_PHASE}{name.lower()}", "name": name, "group": state["group"], "color": state["color"]}


def _columns_of_projects(project_ids):
    """({state id: column}, {project id: [state ids along its path]}, {project id: {column key: state id}}) of the
    states of the given projects, without Annullato and the requests in arrival."""
    states = list(
        State.all_state_objects.filter(project_id__in=project_ids)
        .exclude(group__in=HIDDEN_GROUPS)
        .order_by("project_id", "sequence", "created_at")
        .values("id", "name", "group", "color", "project_id")
    )
    bound = {
        binding.state_id: (binding.template, binding.phase)
        for binding in PhaseBinding.objects.filter(state_id__in=[state["id"] for state in states])
    }
    column_of, order, targets = {}, {}, {}
    for state in states:
        column = _column_of(state, bound.get(state["id"]))
        column_of[state["id"]] = column
        order.setdefault(state["project_id"], []).append(state["id"])
        targets.setdefault(str(state["project_id"]), {}).setdefault(column["key"], str(state["id"]))
    return column_of, order, targets


def phase_targets(project_ids):
    """{project id: {column key: state id}}: the phase a task born on a column gets, in each of the projects."""
    return _columns_of_projects(set(project_ids))[2]


def phase_board(rows, kind_field):
    """What the Board needs to show the real phases as columns, when all its tasks are of one kind of work
    (docs/proposta-bacheca-di-reparto.md, "Come diventa").

    Returns:
    - {state id: column key}, for every state of the projects of `rows`;
    - {kind of work: [column, ...]}: the phases of the template of that kind, in the order of the path, without
      Annullato; a phase made by hand in a project has its own column, at the place of the path where it is in
      that project (check 14); "Da pianificare" only when it has tasks;
    - {project id: {column key: state id}}: where a card left on a column goes, in its own project."""
    column_of, order, targets = _columns_of_projects({row["project_id"] for row in rows})

    paths = {}
    kinds = sorted({row[kind_field] for row in rows if row.get(kind_field)})
    for kind in kinds:
        template = next((one for one in TEMPLATES.values() if one.work_type == kind), None)
        phases = [phase for phase in (template.phases if template else ()) if phase.group not in HIDDEN_GROUPS]
        keys = [phase.key for phase in phases]
        columns = {
            phase.key: {"key": phase.key, "name": phase.name, "group": phase.group, "color": phase.color}
            for phase in phases
        }
        used = set()
        # In the order of the path of each project, so a phase made by hand finds the one before it.
        of_kind = [row for row in rows if row.get(kind_field) == kind and row["state_id"] in column_of]
        of_kind.sort(key=lambda row: (str(row["project_id"]), order[row["project_id"]].index(row["state_id"])))
        for row in of_kind:
            column = column_of[row["state_id"]]
            used.add(column["key"])
            if column["key"] in columns:
                continue
            path = order[row["project_id"]]
            before = next(
                (
                    column_of[state_id]["key"]
                    for state_id in reversed(path[: path.index(row["state_id"])])
                    if column_of[state_id]["key"] in columns
                ),
                None,
            )
            keys.insert(keys.index(before) + 1 if before else 0, column["key"])
            columns[column["key"]] = column
        paths[kind] = [
            columns[key] for key in keys if columns[key]["group"] != "backlog" or key in used
        ]
    return {state_id: column["key"] for state_id, column in column_of.items()}, paths, targets


def can_see(workspace, user):
    """The Sfera: only who is admin of the workspace or project manager in at least one project (28 October)."""
    return person_kind(workspace, user) == COORDINATES


def followed_projects(workspace, user):
    """ "Solo i clienti che segui": the projects of which the person is project manager or responsible."""
    return set(
        ProjectRole.objects.of_members()
        .filter(
            project__workspace=workspace,
            project__deleted_at__isnull=True,
            project__archived_at__isnull=True,
            role__in=(PROJECT_MANAGER, RESPONSIBLE_ROLE),
            member=user,
        ).values_list("project_id", flat=True)
    )
