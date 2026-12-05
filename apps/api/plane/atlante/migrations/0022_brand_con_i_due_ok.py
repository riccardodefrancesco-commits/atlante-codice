# Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

from django.db import migrations
from django.utils.text import slugify

# (phase, name of its state, the phase it comes after): the two OKs of the client the Brand template gets.
NEW_PHASES = (
    ("ok_coordinata", "Ok all'immagine coordinata", "coordinata"),
    ("ok_asset", "Ok agli asset", "asset"),
)
COLOR, GROUP, STEP = "#8E4EC6", "started", 10000


def brand_projects_get_the_two_oks(apps, schema_editor):
    """Rick, 10 November 2026: the Brand template has the client's explicit OK also after Immagine coordinata and
    after Asset (specifica 08). The projects that already follow the Brand template get these two phases, and only
    them, each right after the phase before it. Nothing else is touched (security reviewer, 10 November): a phase
    the admins deleted does not come back, a state made by hand is never renamed or reused (the new states are
    always new), the tasks stay where they are. A project without the phase before (deleted) does not get its OK.
    The template is not applied again here: this is written on its own, so a later change of the template does
    not change what this migration does."""
    ProjectTemplate = apps.get_model("atlante", "ProjectTemplate")
    PhaseBinding = apps.get_model("atlante", "PhaseBinding")
    State = apps.get_model("db", "State")
    live = State._base_manager.filter(deleted_at__isnull=True)
    for row in ProjectTemplate.objects.filter(template="brand", project__deleted_at__isnull=True):
        project_id = row.project_id
        for phase, name, before_phase in NEW_PHASES:
            if PhaseBinding.objects.filter(project_id=project_id, phase=phase).exists():
                continue
            before = (
                PhaseBinding.objects.filter(
                    project_id=project_id, template="brand", phase=before_phase, state__deleted_at__isnull=True
                )
                .select_related("state")
                .first()
            )
            if before is None:
                continue
            states = live.filter(project_id=project_id)
            following = (
                states.filter(sequence__gt=before.state.sequence)
                .order_by("sequence")
                .values_list("sequence", flat=True)
                .first()
            )
            sequence = before.state.sequence + (
                (following - before.state.sequence) / 2 if following is not None else STEP
            )
            free, number = name, 2
            while states.filter(name__iexact=free).exists():
                free, number = f"{name} {number}", number + 1
            state = State._base_manager.create(
                project_id=project_id,
                workspace_id=before.state.workspace_id,
                name=free,
                slug=slugify(free),
                color=COLOR,
                group=GROUP,
                sequence=sequence,
            )
            # The place right after the phase before: saving a new state would put it at the end.
            State._base_manager.filter(pk=state.pk).update(sequence=sequence)
            PhaseBinding.objects.create(state_id=state.pk, project_id=project_id, template="brand", phase=phase)


class Migration(migrations.Migration):
    dependencies = [
        ("atlante", "0021_annulla_rimette_com_era"),
        ("db", "0125_reset_project_deploy_board_identity"),
    ]

    operations = [migrations.RunPython(brand_projects_get_the_two_oks, migrations.RunPython.noop)]
