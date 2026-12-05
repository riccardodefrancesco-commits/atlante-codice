# Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Release 0.5: the clean sheet of a task (screen 9, approved by Rick on 27 October; request 21;
docs/specifica/13-design-system.md, "Decisioni del 27 ottobre: scheda della task").

- "Passa a <fase dopo>": next to the title, only for the executor. It takes the task to the next phase of its
  template, as "Approva" does (from the last working phase to "Fatto"). It is off while the round in progress
  is not finished: someone has not looked yet or a correction has no tick ("Si accende dopo le correzioni").
  It is not there in the client's phases, where the buttons of the approval box are. The task always moves by
  hand too, as before.
- The sections open by themselves when there is something for the person; when a person opens or closes one,
  Atlante remembers it for that person and that task (SectionState), on every device.
- Commenti is half open with an @ mention not read yet: the notice of Plane in the inbox. Reading it in the
  sheet marks the notice as read.
"""

from django.db import transaction
from django.utils import timezone

from plane.atlante.models import ClientApproval, InternalReview, PhaseBinding, SectionState
from plane.atlante.phases import (
    _current_executors,
    _state_name,
    phase_of,
    record_by_person,
    work_type,
)
from plane.atlante.reviews import current_block, reviewers
from plane.db.models import IssueActivity, Notification, State

CLOSED_GROUPS = ("completed", "cancelled")
MENTION_SENDER = "in_app:issue_activities:mentioned"
ON_AFTER_CORRECTIONS = "Si accende dopo le correzioni"
ON_AFTER_LOOKS = "Si accende quando hanno guardato tutti"


class SheetError(Exception):
    """What the person asked cannot be done: the message says why, in Italian."""


def next_state(issue):
    """(phase, state) of where "Passa a" takes the task: the next phase of the template, skipping the phase of
    the cover for every task but the cover itself; None, None outside a template, in a closed phase, in a
    client's phase or when the project has no state for it."""
    template, phase = phase_of(issue.state_id)
    if phase is None or phase.back is not None:
        return None, None
    group = State.all_state_objects.filter(pk=issue.state_id).values_list("group", flat=True).first()
    cover = work_type(issue) == "copertina"
    keys = [item.key for item in template.phases if cover or item.key != template.cover_phase]
    if phase.key not in keys:
        keys = [item.key for item in template.phases]
    position = keys.index(phase.key) + 1
    if group in CLOSED_GROUPS or position >= len(keys):
        return None, None
    binding = PhaseBinding.objects.filter(
        project_id=issue.project_id, phase=keys[position], state__deleted_at__isnull=True
    ).first()
    return phase, (State.objects.filter(pk=binding.state_id).first() if binding else None)


def round_reason(issue):
    """Why the phase has not finished what it has to do, or None: the reviewers who have not looked, the
    corrections of the round in progress without a tick."""
    block = current_block(issue)
    if block is None:
        return None
    if block.corrections.filter(done_at__isnull=True).exists():
        return ON_AFTER_CORRECTIONS
    if isinstance(block, InternalReview):
        seen = {str(member_id) for member_id in block.seen.values_list("reviewer_id", flat=True)}
        if not set(reviewers(block)) <= seen:
            return ON_AFTER_LOOKS
    return None


def pass_state(issue, user):
    """What the sheet shows next to the title for this person: None, or the next phase, on or off."""
    if str(user.id) not in {str(member_id) for member_id in _current_executors(issue)}:
        return None
    _, target = next_state(issue)
    if target is None:
        return None
    reason = round_reason(issue)
    return {
        "state_id": str(target.id),
        "name": target.name,
        "enabled": reason is None,
        "reason": reason,
        # Into Fatto: "ho finito" closes the task at once, with the notice of the closing (pezzo 7).
        "closes": target.group == "completed",
    }


def pass_on(issue, user):
    """The executor's "Passa a <fase dopo>": the history says who did it, then the rules of the new phase
    run as for every move."""
    state = pass_state(issue, user)
    if state is None:
        raise SheetError("Passa alla fase dopo solo l'esecutore, e non nelle fasi del cliente.")
    if not state["enabled"]:
        raise SheetError(f"{state['reason']}.")
    _, target = next_state(issue)
    with transaction.atomic():
        # The history writes the name in front: "Virginia Prova ha passato..." (Rick's test of the pezzo 5). Into
        # Fatto the line is "ha chiuso la task, da ...", written for every way of closing (closing.py, pezzo 7).
        if target.group != "completed":
            record_by_person(issue, user, f"ha passato la task alla fase {target.name}.")
        issue.state = target
        issue.save()
    return target


# Sections


def remember(issue, user, section, mode):
    if section not in SectionState.SECTIONS:
        raise SheetError("Sezione sconosciuta.")
    if mode not in (SectionState.CLOSED, SectionState.OPEN):
        raise SheetError("Indica il modo: chiusa oppure aperta.")
    row, created = SectionState.objects.get_or_create(
        issue=issue, member=user, section=section, defaults={"mode": mode}
    )
    if not created:
        row.mode = mode
        row.save(update_fields=["mode", "updated_at", "updated_by"])
    return row


def _mentions(issue, user):
    return Notification.objects.filter(
        receiver=user,
        entity_identifier=issue.id,
        entity_name="issue",
        sender=MENTION_SENDER,
        read_at__isnull=True,
        archived_at__isnull=True,
    )


def unread_mention(issue, user):
    """The newest comment where someone called this person with @ and the notice is not read yet."""
    for notice in _mentions(issue, user).order_by("-created_at"):
        activity_id = ((notice.data or {}).get("issue_activity") or {}).get("id")
        comment_id = (
            IssueActivity.objects.filter(pk=activity_id, issue_id=issue.id)
            .values_list("issue_comment_id", flat=True)
            .first()
            if activity_id
            else None
        )
        if comment_id:
            return {"comment_id": str(comment_id), "at": notice.created_at.isoformat()}
    return None


def mentions_read(issue, user):
    """The person read the comments of the task: the @ notices of this task are read."""
    return _mentions(issue, user).update(read_at=timezone.now())


def _round_moment(issue):
    """When the round in progress started: the review opened or the client asked changes."""
    block = current_block(issue)
    if isinstance(block, InternalReview):
        return block.created_at.isoformat()
    if isinstance(block, ClientApproval) and block.decided_at:
        return block.decided_at.isoformat()
    return None


def sheet_payload(issue, user):
    """What the sheet needs besides Plane's data: the button, the sections as this person left them and
    what is new for them."""
    saved = SectionState.objects.filter(issue=issue, member=user).values_list("section", "mode", "updated_at")
    return {
        "issue_id": str(issue.id),
        "state_name": _state_name(issue),
        "pass": pass_state(issue, user),
        "sections": {section: {"mode": mode, "at": at.isoformat()} for section, mode, at in saved},
        "mention": unread_mention(issue, user),
        "round_since": _round_moment(issue),
    }
