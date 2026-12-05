# Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""The Brand template with the client's explicit OK also after Immagine coordinata and after Asset (Rick, 10
November 2026; specifica 08), and the migration that gives the two new phases to the Brand projects made before:
only those two, without touching what the admins did to the project (security reviewer, 10 November)."""

from importlib import import_module

import pytest
from django.apps import apps

from plane.atlante.models import PhaseBinding
from plane.atlante.phases import apply_template
from plane.atlante.project_templates import TEMPLATES
from plane.atlante.tests.conftest import ADMIN, make_project
from plane.db.models import State

migrate = import_module("plane.atlante.migrations.0022_brand_con_i_due_ok").brand_projects_get_the_two_oks
NEW = ("ok_coordinata", "ok_asset")


def bound(project):
    rows = PhaseBinding.objects.filter(project=project, state__deleted_at__isnull=True).select_related("state")
    return {row.phase: row.state for row in rows}


def as_before(project):
    """The project as a Brand project made before 10 November: without the two new phases."""
    for state in [bound(project)[key] for key in NEW]:
        State.all_state_objects.filter(pk=state.pk).delete()  # really gone, with its link


def live_states(project):
    return list(State.all_state_objects.filter(project=project, deleted_at__isnull=True).order_by("sequence"))


@pytest.mark.unit
@pytest.mark.django_db
def test_the_brand_template_asks_the_client_at_every_step():
    phases = TEMPLATES["brand"].phases
    keys = [phase.key for phase in phases]
    for work, ok in (("coordinata", "ok_coordinata"), ("asset", "ok_asset")):
        assert keys.index(ok) == keys.index(work) + 1
        phase = TEMPLATES["brand"].phase(ok)
        assert (phase.consent, phase.back, phase.deadline) == (True, work, ("calendario", 15))  # an explicit yes


@pytest.mark.unit
@pytest.mark.django_db
def test_old_brand_projects_get_only_the_two_new_oks(team):
    project, _ = make_project(team.ws, "GMPB", [(team.admin, ADMIN)])
    apply_template(project, "brand")
    as_before(project)
    # What the admins did: they deleted "Ok all'analisi" and made an empty column of their own.
    bound(project)["ok_analisi"].delete()
    own = State.objects.create(
        project=project, workspace=team.ws, name="In attesa del fornitore", color="#111111", group="started"
    )
    default = State.objects.filter(project=project, default=True).values_list("pk", flat=True).first()
    before = {state.pk: (state.name, state.color, state.sequence) for state in live_states(project)}
    assert "ok_analisi" not in bound(project) and not set(NEW) & set(bound(project))

    migrate(apps, None)

    phases = bound(project)
    assert phases["ok_coordinata"].name == "Ok all'immagine coordinata" and phases["ok_asset"].name == "Ok agli asset"
    for key in NEW:
        assert (phases[key].group, phases[key].color) == ("started", "#8E4EC6")
    order = [phases[key].sequence for key in ("coordinata", "ok_coordinata", "asset", "ok_asset", "manual")]
    assert order == sorted(order) and len(set(order)) == 5  # each right after the phase before it
    # Nothing else changed: the deleted phase did not come back, the admins' column is as it was, the two states
    # are new ones, the default state is the same.
    after = {state.pk: (state.name, state.color, state.sequence) for state in live_states(project)}
    assert {pk: after[pk] for pk in before} == before and len(after) == len(before) + 2
    assert "ok_analisi" not in phases
    own.refresh_from_db()
    assert (own.name, own.color) == ("In attesa del fornitore", "#111111")
    assert not PhaseBinding.objects.filter(state=own).exists()
    assert State.objects.filter(project=project, default=True).values_list("pk", flat=True).first() == default

    migrate(apps, None)  # once more: nothing new
    assert {state.pk for state in live_states(project)} == set(after)


@pytest.mark.unit
@pytest.mark.django_db
def test_a_project_without_the_phase_before_does_not_get_its_ok(team):
    project, _ = make_project(team.ws, "GMPC", [(team.admin, ADMIN)])
    apply_template(project, "brand")
    as_before(project)
    bound(project)["asset"].delete()  # the admins deleted Asset: its OK has no place
    other, _ = make_project(team.ws, "ALTV", [(team.admin, ADMIN)])
    apply_template(other, "video")
    video_states = {state.pk for state in live_states(other)}

    migrate(apps, None)

    assert "ok_coordinata" in bound(project) and "ok_asset" not in bound(project)
    assert {state.pk for state in live_states(other)} == video_states  # only the Brand projects
