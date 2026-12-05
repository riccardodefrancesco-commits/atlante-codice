# Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Assaggio C: one automatic rule written once, valid for every project with a template, also the ones
created later (recipe 10, "Scadenze"; docs/specifica/05-automazioni.md, sections 8 and 9)."""

from datetime import date
from io import StringIO

import pytest
from django.core.management import call_command

from plane.atlante import rules
from plane.atlante.models import PhaseBinding, ProjectRole, RuleRun
from plane.atlante.phases import apply_template
from plane.atlante.tests.conftest import ADMIN, MEMBER, make_project, make_user
from plane.db.models import Issue, IssueActivity, IssueAssignee, Notification, WorkspaceMember

WEDNESDAY = date(2026, 11, 11)
FRIDAY, SATURDAY, SUNDAY, MONDAY, TUESDAY = (date(2026, 11, d) for d in (13, 14, 15, 16, 17))


def phase_state(project, phase):
    return PhaseBinding.objects.get(project=project, phase=phase).state


def task(project, phase, due, doer=None, name="Lavoro inventato"):
    issue = Issue.objects.create(
        project=project, workspace=project.workspace, name=name, state=phase_state(project, phase), target_date=due
    )
    if doer is not None:
        IssueAssignee.objects.create(issue=issue, assignee=doer, project=project, workspace=project.workspace)
    return issue


def notices(person):
    return list(
        Notification.objects.filter(receiver=person, data__issue_activity__field="atlante_rule")
        .order_by("created_at")
        .values_list("data__issue_activity__new_value", flat=True)
    )


@pytest.fixture
def post(team, video):
    """A second project with another template, in the same workspace: the same rule holds."""
    project, _ = make_project(team.ws, "ALFS", [(team.admin, ADMIN), (video.giulia, MEMBER), (video.edoardo, MEMBER)])
    apply_template(project, "post")
    ProjectRole.objects.create(project=project, role="account", member=video.giulia)
    return project


@pytest.mark.unit
@pytest.mark.django_db
def test_one_rule_for_every_project_with_a_template(team, video, post):
    reel = task(video.project, "montaggio", date(2026, 11, 12), video.virginia, "Reel di novembre")
    carousel = task(post, "grafica", date(2026, 11, 12), video.edoardo, "Carosello di novembre")
    plain, plain_states = make_project(team.ws, "INT", [(team.admin, ADMIN), (team.membro, MEMBER)])
    IssueAssignee.objects.create(
        issue=Issue.objects.create(
            project=plain,
            workspace=team.ws,
            name="Senza modello",
            state=plain_states["started"],
            target_date=date(2026, 11, 12),
        ),
        assignee=team.membro,
        project=plain,
        workspace=team.ws,
    )

    done = rules.daily(WEDNESDAY)

    assert {action.issue for action in done} == {reel, carousel}
    assert notices(video.virginia) == ["consegna il 12 novembre 2026"]
    assert notices(video.edoardo) == ["consegna il 12 novembre 2026"]
    assert notices(team.membro) == []  # a project without a template is not in the scope
    line = IssueActivity.objects.get(issue=reel, comment__startswith="Regola «Scadenze»")
    assert line.actor.display_name == "Atlante"
    assert "tutti i progetti con un modello" in line.comment
    assert RuleRun.objects.count() == 2
    # Never twice for the same delivery.
    assert rules.daily(WEDNESDAY) == []

    # A project created later follows the rule at once: no copy of the rule to make.
    other = make_user("ilaria")
    WorkspaceMember.objects.create(workspace=team.ws, member=other, role=MEMBER)
    new, _ = make_project(team.ws, "ZETV", [(team.admin, ADMIN), (other, MEMBER)])
    apply_template(new, "video")
    late = task(new, "montaggio", date(2026, 11, 12), other)
    assert [action.issue for action in rules.daily(WEDNESDAY)] == [late]


@pytest.mark.unit
@pytest.mark.django_db
def test_friday_covers_the_weekend_and_monday_the_late_ones(team, video):
    due = {
        day: task(video.project, "montaggio", day, video.virginia, f"Consegna {day}")
        for day in (SATURDAY, SUNDAY, MONDAY, TUESDAY)
    }
    assert {action.issue for action in rules.daily(FRIDAY)} == {due[SATURDAY], due[SUNDAY], due[MONDAY]}

    friday_late = task(video.project, "montaggio", FRIDAY, video.virginia, "Consegna di venerdì")
    closed = task(video.project, "fatto", FRIDAY, video.virginia, "Già fatta")
    done = rules.daily(MONDAY)
    assert {(action.issue, action.kind) for action in done} == {
        (friday_late, "dopo"),
        (due[SATURDAY], "dopo"),
        (due[SUNDAY], "dopo"),
        (due[TUESDAY], "prima"),
    }
    assert closed not in {action.issue for action in done}
    # The late ones go to who executes now, once, with the delivery; not to the responsible person, who sees them
    # in the Home (Rick, 28 October; pezzo 5, "In ritardo").
    late = Notification.objects.filter(receiver=video.virginia, data__issue_activity__field="atlante_late")
    assert late.filter(data__issue_activity__new_value="2026-11-13").count() == 1
    assert late.first().data["atlante"]["kind"] == "in_ritardo"
    assert not Notification.objects.filter(receiver=video.davide, data__issue_activity__field="atlante_late").exists()


@pytest.mark.unit
@pytest.mark.django_db
def test_quiet_on_days_off_and_while_the_client_has_the_work(team, video):
    task(video.project, "montaggio", MONDAY, video.virginia)
    assert rules.daily(SUNDAY) == []
    assert rules.daily(date(2026, 12, 25)) == []  # Natale
    waiting = task(video.project, "approvazione_cliente", date(2026, 11, 12), video.davide)
    assert waiting not in {action.issue for action in rules.daily(WEDNESDAY)}


@pytest.mark.unit
@pytest.mark.django_db
def test_nobody_on_the_task_the_responsible_person_hears_it(team, video):
    alone = task(video.project, "montaggio", date(2026, 11, 12))
    (action,) = rules.daily(WEDNESDAY)
    assert action.issue == alone and action.receivers == (video.davide.id,)


@pytest.mark.unit
@pytest.mark.django_db
def test_a_new_delivery_date_is_a_new_reminder(team, video):
    reel = task(video.project, "montaggio", date(2026, 11, 12), video.virginia)
    rules.daily(WEDNESDAY)
    Issue.objects.filter(pk=reel.pk).update(target_date=date(2026, 11, 19))
    assert [action.issue for action in rules.daily(date(2026, 11, 18))] == [reel]
    assert notices(video.virginia) == ["consegna il 12 novembre 2026", "consegna il 19 novembre 2026"]


@pytest.mark.unit
@pytest.mark.django_db
def test_the_trial_run_changes_nothing(team, video, post):
    task(video.project, "montaggio", date(2026, 11, 12), video.virginia, "Reel di novembre")
    out = StringIO()
    call_command("atlante_regole", "--prova", "--giorno", "2026-11-11", stdout=out)
    report = out.getvalue()
    assert "Regola «Scadenze» (ricetta 10)" in report
    assert "oggi 2." in report  # the video and the post project
    assert "DLTV-" in report and "«consegna il 12 novembre 2026»" in report
    assert not RuleRun.objects.exists()
    assert not Notification.objects.exists()
