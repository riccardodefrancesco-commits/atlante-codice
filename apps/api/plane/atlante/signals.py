# Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

from crum import get_current_user
from django.db.models.signals import post_save, pre_save
from django.dispatch import receiver

from plane.atlante.closing import (
    cancel_covers,
    covers_left_cancelled,
    mover,
    phase_changed,
    remember,
    snapshot,
    undo_move,
    undo_of,
)
from plane.atlante.duplicate import mark_used
from plane.atlante.my_work import record_part_done
from plane.atlante import registro
from plane.atlante.models import ProjectRole, TaskRole
from plane.atlante.notices import closed_for_followers, comment_notices, delivery_moved, role_chosen
from plane.atlante.project_templates import ROLE_CHOSEN_IN
from plane.atlante.phases import after_publication_changed, enter_phase, publication_of, task_saved
from plane.db.models import FileAsset, Issue, IssueComment, IssueLink, ProjectMember, User, WorkspaceMember
from plane.license.models import Instance


@receiver(pre_save, sender=Instance)
def keep_telemetry_disabled(sender, instance, **kwargs):
    """Atlante never sends usage data to Plane.

    Plane turns telemetry on by default (model default, first-run admin form,
    admin settings). Whatever path saves the instance, the flag stays off.
    """
    instance.is_telemetry_enabled = False


@receiver(post_save, sender=Issue)
def run_phase_rule(sender, instance, created, raw=False, **kwargs):
    """A task moved to another phase: the rule of the phase picks executor and delivery date.
    Any other change: someone assigned by hand, or a new urgency, sets the delivery date.

    Any path that saves the task counts (board, list, task page, API). Plane's serializer sets
    the assignees before saving, so the rule has the last word. A new task is handled at the
    end of its creation (enter_phase(created=True) in Plane's serializers), so that the people
    chosen in the form are already there.
    """
    if raw or created:
        return
    # A copy made with "Duplica" that somebody else changes is no longer to take away with "Annulla la copia".
    mark_used(instance.id, others_only=True)
    due_before = getattr(instance, "_atlante_due_before", instance.target_date)
    moved = due_before != instance.target_date
    if "state_id" in (getattr(instance, "_changes_on_save", None) or ()):
        before_id = instance.old_values.get("state_id")
        # A copy made with "Duplica" that moves to another phase is a task like the others: no "Annulla la copia".
        mark_used(instance.id)
        closed_before = getattr(instance, "_atlante_closed_before", None)
        undone = undo_of(instance, before_id, mover())
        if undone is not None:
            # "Annulla", or the same person bringing the task back at once: exactly as it was, no rule of the phase
            # and no notice (pezzo 7, prova del 5 novembre, segnalazione A).
            undo_move(instance, undone)
            phase_changed(instance, before_id, closed_before)
            covers_left_cancelled(instance, before_id)
            return
        # Into Fatto: how the task was, for an exact "Annulla" of the closing.
        before = snapshot(instance, due_before) if instance.state and instance.state.group == "completed" else None
        # Before the new phase changes the executors: who leaves their phase has finished their part.
        record_part_done(instance, before_id)
        entry = enter_phase(instance)
        closed_for_followers(instance)
        remember(entry, before, instance)
        # Closed in Fatto, or back from it: the history; "Annulla" takes back what the move started (pezzo 7).
        phase_changed(instance, before_id, closed_before)
        # A video into Annullato takes its cover with it (Rick, 10 November).
        cancel_covers(instance, before_id)
        # Back from Annullato the cover stays cancelled: the history of the video says it (Rick, 10 November).
        covers_left_cancelled(instance, before_id)
    else:
        task_saved(instance)
        if moved:
            delivery_moved(instance)
        if due_before != instance.target_date:  # by hand, or with the urgency
            after_publication_changed(instance, due_before, publication_of(instance))


@receiver(pre_save, sender=Issue)
def remember_due(sender, instance, raw=False, **kwargs):
    """The delivery before the save, for "Consegna spostata" (Plane tracks only the phase), and when the task was
    closed, for "Annulla" of a closing (pezzo 7)."""
    if raw or instance._state.adding:
        return
    instance._atlante_due_before, instance._atlante_closed_before = (
        Issue.all_objects.filter(pk=instance.pk).values_list("target_date", "completed_at").first() or (None, None)
    )


@receiver(post_save, sender=TaskRole)
def choose_role_done(sender, instance, created, raw=False, **kwargs):
    """The editor chosen on a video: the notice "Scegli editor e urgenza" closes by itself (Rick, 16 November)."""
    if created and not raw and instance.role in ROLE_CHOSEN_IN.values():
        role_chosen(instance.issue_id, instance.role)


@receiver(post_save, sender=IssueComment)
def tell_the_comment(sender, instance, created, raw=False, **kwargs):
    """A new comment: to who executes, the responsible, who follows the task and who already wrote (notices.py)."""
    if raw or not created or instance.issue_id is None:
        return
    mark_used(instance.issue_id)  # a comment on a copy: somebody is working on it
    comment_notices(instance)


@receiver(post_save, sender=IssueLink)
@receiver(post_save, sender=FileAsset)
def work_on_a_copy(sender, instance, created, raw=False, **kwargs):
    """A link or a file added to a copy by somebody other than who made it: their work, not to take away with
    "Annulla la copia" (duplicate.mark_used)."""
    # A file of a task not saved yet arrives with an empty identifier, not None: there is no task to look for
    if raw or not created or not getattr(instance, "issue_id", None):
        return
    mark_used(instance.issue_id, others_only=True)


def _roles_go(workspace, person, roles_query, project=None):
    """The roles of Atlante of a person who left the team go away, with a line in the register: put back later as a
    simple member, they do not get "Project manager" back by themselves (second security review of the giro di fine
    0.5)."""
    roles = sorted(roles_query.values_list("role", flat=True))
    if not roles:
        return
    roles_query.delete()
    detail = f"{person.first_name or person.display_name}: {', '.join(roles)}"
    registro.write(workspace, get_current_user(), "ruoli_tolti", detail, project)


@receiver(post_save, sender=ProjectMember)
def roles_go_with_the_project(sender, instance, created, raw=False, **kwargs):
    """Taken away from a project, or made a guest of it."""
    if raw or (instance.is_active and instance.role >= 15) or instance.member_id is None:
        return
    roles = ProjectRole.objects.filter(project_id=instance.project_id, member_id=instance.member_id)
    _roles_go(instance.workspace, instance.member, roles, instance.project)


@receiver(post_save, sender=WorkspaceMember)
def roles_go_with_the_workspace(sender, instance, created, raw=False, **kwargs):
    """Taken away from the workspace, gone by themselves or made a guest of it: Plane changes the rows of the projects
    in one go (no signal), then saves this one."""
    if raw or (instance.is_active and instance.role >= 15) or instance.member_id is None:
        return
    roles = ProjectRole.objects.filter(project__workspace_id=instance.workspace_id, member_id=instance.member_id)
    _roles_go(instance.workspace, instance.member, roles)


@receiver(post_save, sender=User)
def roles_go_with_the_account(sender, instance, created, raw=False, **kwargs):
    """An account switched off: no role of Atlante left anywhere."""
    if raw or created or instance.is_active:
        return
    for workspace_id in (
        ProjectRole.objects.filter(member=instance).values_list("project__workspace_id", flat=True).distinct()
    ):
        roles = ProjectRole.objects.filter(project__workspace_id=workspace_id, member=instance)
        _roles_go(roles.first().project.workspace, instance, roles)
