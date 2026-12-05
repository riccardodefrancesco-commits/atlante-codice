# Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""The example of the list of projects (compito 03, pezzo 6; regole_progetti.py of zeta3-progetti), on top of the
example day of the Home: the invented logos and symbols of Alfa Biscotti, Delta Vini and Gamma Palestre (Beta Moda
has none, as in the designs) and a project with an end, "Gamma Palestre · Brand", which counts the whole project.
Only invented clients and works: python manage.py atlante_dati_prova --elenco-progetti."""

from datetime import timedelta

from django.utils import timezone

from plane.atlante import client_images
from plane.atlante import example_day
from plane.atlante.example_day import ADMIN, MEMBER
from plane.atlante.models import Client, PhaseBinding, ProjectClient, ProjectRole, ProjectTemplate
from plane.atlante.phases import apply_template
from plane.atlante.project_templates import TEMPLATES
from plane.db.models import Issue, Project, ProjectIdentifier, ProjectMember, State, User

# Drawn here, as the marks of the designs (gen21.py): a biscuit, a triangle, a square with a corner.
MARKS = {
    "Alfa Biscotti": (
        "#A5261D",
        '<circle cx="12" cy="12" r="9" stroke="{c}" stroke-width="2" fill="none"/>'
        '<circle cx="9" cy="9.5" r="1.3" fill="{c}"/><circle cx="14.5" cy="10" r="1.3" fill="{c}"/>'
        '<circle cx="11.5" cy="15" r="1.3" fill="{c}"/>',
        '<text x="34" y="17" font-family="Inter, Arial, sans-serif" font-size="15" font-style="italic" '
        'font-weight="700" fill="{c}">Alfa Biscotti</text>',
        140,
    ),
    "Delta Vini": (
        "#1A4EB7",
        '<path d="M12 3 L21 20 H3 Z" stroke="{c}" stroke-width="2" fill="none" stroke-linejoin="round"/>'
        '<path d="M12 10 L15.5 16.5 H8.5 Z" fill="{c}"/>',
        '<text x="34" y="17" font-family="Inter, Arial, sans-serif" font-size="13" font-weight="700" '
        'letter-spacing="3" fill="{c}">DELTA VINI</text>',
        150,
    ),
    "Gamma Palestre": (
        "#25743B",
        '<rect x="3" y="3" width="18" height="18" rx="4" fill="{c}"/>'
        '<path d="M8 17 V8 H16" stroke="white" stroke-width="2.4" fill="none" stroke-linecap="round"/>',
        '<text x="34" y="17" font-family="Inter, Arial, sans-serif" font-size="13" font-weight="700" '
        'letter-spacing="1.5" fill="{c}">GAMMA PALESTRE</text>',
        180,
    ),
}

BRAND_PROJECT = ("GMPB", "Gamma Palestre · Brand", "Gamma Palestre")
# An archived project, for the filter Archiviati and "Ripristina" / "Elimina".
ARCHIVED_PROJECT = ("BTMA", "Beta Moda · Sfilata 2025", "Beta Moda")
# 30 tasks, 18 done; of the 12 open, 2 late: "18 di 30 fatte", "12 aperte · 2 in ritardo".
DONE = (
    "Call di brief con il titolare",
    "Questionario sul marchio",
    "Analisi delle palestre vicine",
    "Pubblico e tono di voce",
    "Presentazione dell'analisi",
    "Moodboard energia",
    "Moodboard natura",
    "Direzione creativa scelta",
    "Primi schizzi del logo",
    "Logo: proposta A",
    "Logo: proposta B",
    "Scelta della tipografia",
    "Palette dei colori",
    "Ok al logo",
    "Biglietti da visita",
    "Carta intestata",
    "Tessera dei soci",
    "Firma delle email",
)
OPEN = (
    ("Insegna dell'ingresso", -3),
    ("Divise dello staff", -1),
    ("Borraccia e asciugamano", 2),
    ("Icone dei corsi", 4),
    ("Cartelli della sala pesi", 6),
    ("Modelli per i social", 8),
    ("Copertina del sito", 10),
    ("Volantino di apertura", 12),
    ("Manuale: logo e colori", 15),
    ("Manuale: tipografia", 17),
    ("Manuale: esempi d'uso", 19),
    ("Presentazione finale", 22),
)


def svg(name, symbol=False, color=None):
    """The mark in the color of the client, as in the designs."""
    fixed, mark, words, width = MARKS[name]
    color = color or fixed
    if symbol:
        return (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" width="96" height="96">'
            f"{mark.format(c=color)}</svg>"
        )
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} 24" width="{width * 2}" height="48">'
        f"{mark.format(c=color)}{words.format(c=color)}</svg>"
    )


def logos(workspace):
    """Logo and symbol for the clients that have them in the designs; Beta Moda stays without."""
    given = []
    for client in Client.objects.filter(workspace=workspace, name__in=MARKS):
        if client_images.current(client, "logo") is None:
            client_images.save(client, "logo", svg(client.name, color=client.color).encode(), "image/svg+xml")
            client_images.save(
                client, "simbolo", svg(client.name, symbol=True, color=client.color).encode(), "image/svg+xml"
            )
            given.append(client.name)
    return given


def social_models(workspace):
    """The projects "· Social" of the example day had the model Video (prova del pezzo 6): they get the model of the
    posts. A state of a video phase that has a place in the posts takes its name, so the model keeps it with its
    tasks; the other tasks go to the phase of example_day.POST_PHASES. The video phases left without tasks (Da
    girare, Girato...) are put away as Plane does with an empty state. The people stay the same. Returns the names of
    the projects changed; a second time, none."""
    post_names = {phase.key: phase.name for phase in TEMPLATES["post"].phases}
    changed = []
    for code in sorted(example_day.SOCIAL):
        project = Project.objects.filter(workspace=workspace, identifier=code).first()
        template = ProjectTemplate.objects.filter(project=project).values_list("template", flat=True).first()
        if project is None or template != "video":
            continue
        bindings = list(PhaseBinding.objects.filter(project=project).select_related("state"))
        before = {binding.state_id: binding.phase for binding in bindings}
        taken = {name.casefold() for name in State.objects.filter(project=project).values_list("name", flat=True)}
        for binding in bindings:
            target = example_day.phase_in(code, binding.phase)
            name = post_names.get(target)
            if target != binding.phase and name and name.casefold() not in taken:
                binding.state.name = name
                binding.state.save(update_fields=["name"])
                taken.add(name.casefold())
        apply_template(project, "post")
        after = dict(PhaseBinding.objects.filter(project=project).values_list("phase", "state_id"))
        for issue_id, state_id in Issue.all_objects.filter(project=project).values_list("id", "state_id"):
            phase = before.get(state_id)
            target = after.get(example_day.phase_in(code, phase)) if phase else None
            if target and target != state_id:
                # Only the state: the executors and the history stay as they were.
                Issue.all_objects.filter(pk=issue_id).update(state_id=target)
        for state in State.objects.filter(project=project, id__in=before).exclude(id__in=after.values()):
            if not Issue.all_objects.filter(state=state).exists():
                # As Plane's delete of an empty state: only marked as deleted.
                State.objects.filter(pk=state.pk).update(deleted_at=timezone.now())
        changed.append(project.name)
    return changed


def brand_project(workspace, today):
    """ "Gamma Palestre · Brand": Alessandra is the Account, Elena the graphic designer, Rick reviews."""
    code, name, client_name = BRAND_PROJECT
    if Project.objects.filter(workspace=workspace, identifier=code).exists():
        return 0
    team = {user.first_name.lower(): user for user in User.objects.filter(member_workspace__workspace=workspace)}
    owner = workspace.owner
    project = Project.objects.create(workspace=workspace, name=name, identifier=code, network=2, created_by=owner)
    ProjectIdentifier.objects.create(name=code, project=project, workspace=workspace)
    for handle in ("rick", "davide", "alessandra", "elena"):
        user = team.get(handle)
        if user and not ProjectMember.objects.filter(project=project, member=user).exists():
            role = ADMIN if user == owner else MEMBER
            ProjectMember.objects.create(project=project, member=user, role=role, workspace=workspace)
    if not ProjectMember.objects.filter(project=project, member=owner).exists():
        ProjectMember.objects.create(project=project, member=owner, role=ADMIN, workspace=workspace)
    apply_template(project, "brand")
    for role, handle in (
        ("account", "alessandra"),
        ("project_manager", "davide"),
        ("grafico", "elena"),
        ("revisore_interno", "rick"),
    ):
        if handle in team:
            ProjectRole.objects.create(project=project, role=role, member=team[handle])
    client = Client.objects.get(workspace=workspace, name=client_name)
    ProjectClient.objects.create(project=project, client=client, workspace=workspace)
    states = {b.phase: b.state for b in PhaseBinding.objects.filter(project=project).select_related("state")}
    for index, title in enumerate(DONE):
        Issue.objects.create(
            project=project,
            workspace=workspace,
            name=title,
            state=states["fatto"],
            target_date=today - timedelta(days=60 - 3 * index),
        )
    phases = ("coordinata", "coordinata", "asset", "asset", "asset", "asset", "asset", "asset", "manual", "manual")
    for index, (title, days) in enumerate(OPEN):
        phase = phases[index] if index < len(phases) else "approvazione_cliente"
        Issue.objects.create(
            project=project,
            workspace=workspace,
            name=title,
            state=states[phase],
            target_date=today + timedelta(days=days),
        )
    return len(DONE) + len(OPEN)


def archived_project(workspace, today):
    """ "Beta Moda · Sfilata 2025", finished and archived: it shows only with Archiviati."""
    code, name, client_name = ARCHIVED_PROJECT
    if Project.objects.filter(workspace=workspace, identifier=code).exists():
        return 0
    owner = workspace.owner
    project = Project.objects.create(workspace=workspace, name=name, identifier=code, network=2, created_by=owner)
    ProjectIdentifier.objects.create(name=code, project=project, workspace=workspace)
    ProjectMember.objects.create(project=project, member=owner, role=ADMIN, workspace=workspace)
    alessandra = User.objects.filter(member_workspace__workspace=workspace, first_name="Alessandra").first()
    if alessandra and alessandra != owner:
        ProjectMember.objects.create(project=project, member=alessandra, role=MEMBER, workspace=workspace)
    apply_template(project, "video")
    if alessandra:
        ProjectRole.objects.create(project=project, role="account", member=alessandra)
    ProjectClient.objects.create(
        project=project, client=Client.objects.get(workspace=workspace, name=client_name), workspace=workspace
    )
    done = PhaseBinding.objects.get(project=project, phase="fatto").state
    titles = ("Reel della sfilata", "Foto del backstage", "Intervista alla stilista", "Post di chiusura")
    for index, title in enumerate(titles):
        Issue.objects.create(
            project=project,
            workspace=workspace,
            name=title,
            state=done,
            target_date=today - timedelta(days=300 - index),
        )
    project.archived_at = timezone.now()
    project.save(update_fields=["archived_at"])
    return len(titles)
