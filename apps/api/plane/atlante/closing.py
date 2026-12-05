# Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Closing a task in Fatto (compito 03, pezzo 7; docs/proposta-chiudere-e-duplicare.md of zeta3-progetti, approved
by Rick on 29 October 2026).

A task is closed when it arrives in a phase of Plane's group "completed" (Fatto), whatever the way: dragged on the
board, "Passa a Fatto" in the sheet, "ho finito" at the last phase. It closes anyway when something is left behind
(phases skipped, corrections without a tick, sub-tasks to do): the notice says what, in yellow, and the history
writes it. When everything is in order, Faust may celebrate, as the person chose in "Festeggia con Faust".

"Annulla" (or the same person bringing the task back at once) puts the task back exactly as it was: phase, place,
executor, delivery, review rounds and "Visto", approvals, covers; no rule of the phase runs again and no notice
starts (prova del 5 novembre, segnalazione A). The history writes only the return, and what the move started (the
notices, the part done in "Fatte oggi") is taken back, as if it never happened.

The channels of the task arrive with the 0.6 (docs/proposta-canali.md): `open_channels` is where they hook in."""

from datetime import date, datetime, timedelta

from crum import get_current_user
from django.utils import timezone

from plane.atlante.models import (
    ClientApproval,
    Correction,
    InternalReview,
    PartDone,
    PersonPreference,
    PhaseBinding,
    PhaseEntry,
    ProjectTemplate,
    TaskAssignment,
)
from plane.atlante.phases import phase_of, record_by_person, today, work_type
from plane.atlante.projects_list import CONTINUOUS, project_tasks
from plane.db.models import Issue, IssueActivity, Notification, State
from plane.utils.exception_logger import log_exception

CLOSED_GROUPS = ("completed", "cancelled")
# "Annulla" stays 5 seconds on the screen; the return within this time takes back what the closing started.
UNDO_WINDOW = timedelta(minutes=2)
# How long after a save Plane's worker may write its line of the move: the lines that follow it wait this much.
MOVE_WINDOW = timedelta(minutes=10)
# More phases skipped than this: "Ha saltato 6 fasi, da Script a Schedulato o pubblicato."
NAMED_SKIPS = 3


def _state(state_id):
    return State.all_state_objects.filter(pk=state_id).first() if state_id else None


def is_closing(before, after):
    return after is not None and after.group == "completed" and (before is None or before.group != "completed")


def is_reopening(before, after):
    """Back from Fatto to a phase of the path (not to Annullato: that is not a reopening)."""
    return (
        before is not None
        and before.group == "completed"
        and after is not None
        and after.group not in ("completed", "cancelled")
    )


def skipped_phases(issue, before, after):
    """The phases of the path between `before` and `after` the task did not go through, in order. The path of the
    template, without the phase of the cover for every task but the cover (as "Passa a" does); outside a template,
    the open phases between the two in the order of the board."""
    if before is None or after is None:
        return []
    template, start = phase_of(before.id)
    _, end = phase_of(after.id)
    if template is not None and start is not None and end is not None:
        cover = work_type(issue) == "copertina"
        keys = [phase.key for phase in template.phases if cover or phase.key != template.cover_phase]
        if start.key in keys and end.key in keys:
            middle = keys[keys.index(start.key) + 1 : keys.index(end.key)]
            states = {
                binding.phase: binding.state
                for binding in PhaseBinding.objects.filter(
                    project_id=issue.project_id, phase__in=middle, state__deleted_at__isnull=True
                ).select_related("state")
            }
            return [states[key] for key in middle if key in states]
    return list(
        State.objects.filter(
            project_id=issue.project_id,
            group__in=("unstarted", "started"),
            sequence__gt=before.sequence,
            sequence__lt=after.sequence,
        ).order_by("sequence")
    )


def open_channels(issue):
    """The channels of the task without a tick. They arrive with the 0.6 (docs/proposta-canali.md): then this gives
    their number, the notice says "2 canali senza spunta" and the last tick closes the task by itself (the notice to
    who put it). Until then None: nothing to say."""
    return None


def open_items(issue):
    """What is still open in the task: corrections without a tick, sub-tasks to do, channels without a tick."""
    return {
        "corrections": Correction.objects.filter(issue=issue, done_at__isnull=True).count(),
        "subtasks": Issue.issue_objects.filter(parent=issue).exclude(state__group__in=CLOSED_GROUPS).count(),
        "channels": open_channels(issue),
    }


def _plural(count, one, many):
    return f"{count} {one if count == 1 else many}"


def _names(names):
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " e " + names[-1]


def skipped_text(names):
    """ "Ha saltato Approvazione cliente e Schedulato o pubblicato." """
    if not names:
        return ""
    if len(names) > NAMED_SKIPS:
        return f"Ha saltato {len(names)} fasi, da {names[0]} a {names[-1]}."
    return f"Ha saltato {_names(names)}."


def open_text(items):
    """ "Restano 2 correzioni senza spunta e 1 sotto-task da fare." """
    pieces = []
    if items.get("corrections"):
        pieces.append(_plural(items["corrections"], "correzione senza spunta", "correzioni senza spunta"))
    if items.get("subtasks"):
        pieces.append(_plural(items["subtasks"], "sotto-task da fare", "sotto-task da fare"))
    if items.get("channels"):
        pieces.append(_plural(items["channels"], "canale senza spunta", "canali senza spunta"))
    if not pieces:
        return ""
    verb = "Resta" if len(pieces) == 1 and pieces[0].startswith("1 ") else "Restano"
    return f"{verb} {_names(pieces)}."


# Faust ------------------------------------------------------------------------------------------------------------


def faust_choice(user):
    row = PersonPreference.objects.filter(member=user).only("faust").first()
    return row.faust if row else PersonPreference.SPECIAL


def special_moment(issue, user):
    """ "Nei momenti speciali": the last task the person had for today, the last open task of a project with an end,
    the last of the month in a continuous project (Social, Video, YouTube, ADV). Asked before the task moves."""
    from plane.atlante.home import in_the_home
    from plane.atlante.my_work import person_rows

    day = today()
    others = project_tasks().filter(project_id=issue.project_id).exclude(pk=issue.pk)
    others = others.exclude(state__group__in=CLOSED_GROUPS).exclude(parent=issue)
    template = ProjectTemplate.objects.filter(project_id=issue.project_id).values_list("template", flat=True).first()
    if template in CONTINUOUS:
        due = issue.target_date
        if due and (due.year, due.month) == (day.year, day.month):
            first = day.replace(day=1)
            following = (first + timedelta(days=32)).replace(day=1)
            if not others.filter(target_date__gte=first, target_date__lt=following).exists():
                return True
    elif not others.exists():
        return True
    # The last one for today: it was in the person's Home today (late or due today) and nothing else is.
    rows = [row for row in in_the_home(person_rows(issue.workspace, user, day, with_pass=False), day)]
    today_rows = [row for row in rows if row["bucket"] in ("ritardo", "oggi") and row["part"] == "adesso"]
    others = [row for row in today_rows if row["id"] != str(issue.id)]
    # Asked while the closing is being saved (the board saves first): the task may already be closed, and then it is
    # not in the Home any more; that it was the person's shows in the part they have just finished.
    was_mine = len(others) < len(today_rows) or (
        issue.target_date is not None
        and issue.target_date <= day
        and PartDone.objects.filter(issue=issue, member=user, created_at__gte=timezone.now() - UNDO_WINDOW).exists()
    )
    return was_mine and not others


def wants_faust(issue, user):
    choice = faust_choice(user)
    if choice == PersonPreference.NEVER:
        return False
    return choice == PersonPreference.ALWAYS or special_moment(issue, user)


def summary(issue, user, before, after):
    """What the notice of a closing says, asked just before the task moves from `before` to `after` (Fatto):
    the phases skipped, what is still open, whether Faust celebrates (only when everything is in order)."""
    skipped = [state.name for state in skipped_phases(issue, before, after)]
    items = open_items(issue)
    in_order = not skipped and not any(items.values())
    return {
        "code": f"{issue.project.identifier}-{issue.sequence_id}",
        "name": issue.name,
        "from": before.name if before else None,
        "skipped": skipped,
        "skipped_text": skipped_text(skipped),
        **items,
        "open_text": open_text(items),
        "in_order": in_order,
        "faust": in_order and wants_faust(issue, user),
    }


# The history and "Annulla" ----------------------------------------------------------------------------------------


def _actor():
    user = get_current_user()
    return user if user is not None and not user.is_anonymous else None


mover = _actor

# The notices the rule of a phase sends when a task enters it: an exact "Annulla" takes them back.
RULE_NOTICES = (
    "atlante_phase",
    "atlante_to_assign",
    "atlante_to_review",
    "atlante_after_publication",
    "atlante_closed",
)


def _iso(day):
    return day.isoformat() if day else None


def _day(text):
    return date.fromisoformat(text) if text else None


def _executors_of(issue):
    from plane.atlante.phases import _current_executors  # phases uses this module's neighbours

    return sorted(str(member_id) for member_id in _current_executors(issue))


def snapshot(issue, due_before):
    """How the task is just before a move, for an exact "Annulla": delivery, executors, the day they were assigned,
    the client approvals and internal reviews still open, the deliveries of its covers."""
    from plane.atlante.approvals import OPEN

    assignment = TaskAssignment.objects.filter(issue=issue).values("assigned_on", "priority").first() or {}
    return {
        # Everything the move does (notices, approvals, reviews) comes after this moment.
        "moved_at": timezone.now().isoformat(),
        "target_date": _iso(due_before),
        "assignees": _executors_of(issue),
        "assigned_on": _iso(assignment.get("assigned_on")),
        "assignment_priority": assignment.get("priority", ""),
        "approvals": {str(a.id): a.status for a in ClientApproval.objects.filter(issue=issue, status__in=OPEN)},
        "reviews": {
            str(r.id): r.reviewer_ids for r in InternalReview.objects.filter(issue=issue, closed_at__isnull=True)
        },
        "covers": {str(cover.id): _iso(cover.target_date) for cover in Issue.issue_objects.filter(parent=issue)},
    }


def remember(entry, before, issue):
    """After the move into Fatto: what the task was before, what the move left (so "Annulla" puts back only what
    nobody changed in the meantime) and the notices the move sent (so "Annulla" takes back those and only those)."""
    if entry is None or before is None:
        return
    assignment = TaskAssignment.objects.filter(issue=issue).values("assigned_on", "priority").first() or {}
    sent = Notification.objects.filter(
        entity_identifier=issue.id,
        entity_name="issue",
        created_at__gte=datetime.fromisoformat(before["moved_at"]),
        data__issue_activity__field__in=RULE_NOTICES,
    ).exclude(data__atlante__has_key="made_at")  # a notice put off that came back meanwhile is not the move's
    entry.undo = {
        **before,
        "target_date_after": _iso(issue.target_date),
        "assignees_after": _executors_of(issue),
        "assigned_on_after": _iso(assignment.get("assigned_on")),
        "assignment_priority_after": assignment.get("priority", ""),
        "covers_after": {str(cover.id): _iso(cover.target_date) for cover in Issue.issue_objects.filter(parent=issue)},
        "notices": [str(pk) for pk in sent.values_list("id", flat=True)],
    }
    entry.save(update_fields=["undo", "updated_at"])


def undo_of(issue, before_id, actor):
    """The closing this move takes back, or None: the same person brings the task back from Fatto, within the time of
    "Annulla", to the phase it has just come from. A return by somebody else, or later, is a move of its own; so is
    every other move (a step back between two phases keeps the rules of the phases, as before)."""
    if actor is None or not before_id:
        return None
    left = _state(before_id)
    if left is None or left.group != "completed":
        return None
    entries = list(PhaseEntry.objects.filter(issue=issue).order_by("-created_at")[:2])
    if len(entries) < 2:
        return None
    last, previous = entries
    if str(last.state_id) != str(before_id) or str(previous.state_id) != str(issue.state_id):
        return None
    if last.created_by_id != actor.id or last.created_at < timezone.now() - UNDO_WINDOW or not last.undo:
        return None
    return last


def undo_move(issue, entry):
    """ "Annulla": the task exactly as it was before the move `entry` recorded, without the rule of the phase. The
    delivery and the executors go back only if nobody changed them in the meantime; the approvals and reviews the move
    closed are open again, with their "Visto"; what the move opened goes away, with the notices it sent."""
    from plane.atlante.phases import _set_executors

    data = entry.undo
    moved = data.get("moved_at")
    since = datetime.fromisoformat(moved) if moved else entry.created_at
    if _iso(issue.target_date) == data.get("target_date_after"):
        Issue.all_objects.filter(pk=issue.pk).update(target_date=_day(data.get("target_date")))
        issue.target_date = _day(data.get("target_date"))
    if _executors_of(issue) == data.get("assignees_after", []):
        _set_executors(issue, data.get("assignees", []))
    TaskAssignment.objects.filter(
        issue=issue,
        assigned_on=_day(data.get("assigned_on_after")),
        priority=data.get("assignment_priority_after", ""),
    ).update(assigned_on=_day(data.get("assigned_on")), priority=data.get("assignment_priority", ""))
    approvals = data.get("approvals", {})
    for pk, status in approvals.items():
        ClientApproval.objects.filter(pk=pk, issue=issue, status=ClientApproval.PASSED).update(status=status)
    ClientApproval.objects.filter(issue=issue, created_at__gte=since).exclude(pk__in=list(approvals)).delete()
    reviews = data.get("reviews", {})
    for pk, reviewer_ids in reviews.items():
        # Only a review this closing closed.
        InternalReview.objects.filter(pk=pk, issue=issue, closed_at__gte=since).update(
            closed_at=None, reviewer_ids=reviewer_ids
        )
    InternalReview.objects.filter(issue=issue, created_at__gte=since).exclude(pk__in=list(reviews)).delete()
    covers_after = data.get("covers_after", {})
    for pk, day in data.get("covers", {}).items():
        # Only if nobody moved it since: a delivery changed by hand in the meantime stays.
        if pk in covers_after:
            Issue.all_objects.filter(pk=pk, parent=issue, target_date=_day(covers_after[pk])).update(
                target_date=_day(day)
            )
    Notification.objects.filter(pk__in=data.get("notices", []), entity_identifier=issue.id).delete()
    entry.delete()


def phase_changed(issue, before_id, closed_at_before=None):
    """After a move (signals.py): the closing and the return in the history; a return within the time of
    "Annulla" takes back what the move started."""
    before, after = _state(before_id), _state(issue.state_id)
    actor = _actor()
    if is_closing(before, after):
        text = f"ha chiuso la task, da {before.name}." if before else "ha chiuso la task."
        skipped = skipped_text([state.name for state in skipped_phases(issue, before, after)])
        extra = " ".join(piece for piece in (skipped, open_text(open_items(issue))) if piece)
        if actor is not None:
            record_by_person(issue, actor, f"{text} {extra}".strip())
    elif is_reopening(before, after) and actor is not None:
        # "nella fase": with "torna in" a phase like "In montaggio" read "in In montaggio" (prova del 9 novembre).
        record_by_person(issue, actor, f"ha riaperto la task: torna nella fase {after.name}.")
    if before is not None and after is not None and before.id != after.id and actor is not None:
        if after.group != "cancelled":
            take_back(issue, before, after, closed_at_before, actor)


def cancel_covers(video, before_id):
    """Rick, 10 November: when a video goes to Annullato its cover goes there too, with a line in the history of
    both. A cover already done stays done (and one already cancelled stays as it is). Returns the covers cancelled.
    The cover is saved as every task that changes phase: its open review and approval close, nobody keeps it.
    Only the covers in the video's own project: the phase they get is a phase of that project (security reviewer,
    10 November)."""
    from plane.atlante.phases import _record, _state_name  # phases uses this module's neighbours

    before, after = _state(before_id), _state(video.state_id)
    if after is None or after.group != "cancelled" or (before is not None and before.group == "cancelled"):
        return []
    covers = [
        cover
        for cover in Issue.issue_objects.filter(
            parent=video, project_id=video.project_id, workspace_id=video.workspace_id
        ).select_related("state", "project")
        if cover.state.group not in CLOSED_GROUPS and work_type(cover) == "copertina"
    ]
    actor = _actor()
    video_code = f"{video.project.identifier}-{video.sequence_id}"
    for cover in covers:
        cover.state = after
        cover.save()
        code = f"{cover.project.identifier}-{cover.sequence_id}"
        if actor is not None:
            record_by_person(cover, actor, f"ha annullato il video {video_code}: anche questa copertina è annullata.")
            record_by_person(
                video, actor, f"ha annullato anche la copertina {code}, insieme al video.", after_move=True
            )
        else:
            _record(cover, _state_name(cover), f"Il video {video_code} è annullato: anche questa copertina è annullata.")
            _record(
                video, _state_name(video), f"Annullata anche la copertina {code}, insieme al video.", after_move=True
            )
    return covers


def lines_after_the_move(rows):
    """Called by Plane's worker when it has written its lines of the history (one line marked ATLANTE in
    bgtasks/issue_activities_task.py). For each "ha impostato la fase su X" the lines of Atlante that tell a
    consequence of that move (marked AFTER_THE_MOVE, with the same phase) and were written before it, during the
    save, go right after it, in their order: first the move, then "ha annullato anche la copertina" (test of 10
    November). Each line moves once. Returns how many moved."""
    from plane.atlante.phases import AFTER_THE_MOVE

    moved = 0
    try:
        for row in rows or ():
            if row.field != "state" or not row.new_identifier or not row.issue_id:
                continue
            moment = row.created_at or timezone.now()
            late = IssueActivity.objects.filter(
                issue_id=row.issue_id,
                field__in=("atlante_task", "atlante_phase"),
                old_value=AFTER_THE_MOVE,
                new_identifier=row.new_identifier,
                created_at__lte=moment,
                created_at__gte=moment - MOVE_WINDOW,
            ).order_by("created_at")
            for index, line in enumerate(late, start=1):
                IssueActivity.objects.filter(pk=line.pk).update(
                    created_at=moment + timedelta(milliseconds=index), old_value=None
                )
                moved += 1
    except Exception as error:  # the order of two lines never stops Plane's work, its notices (security reviewer)
        log_exception(error)
    return moved


def covers_left_cancelled(video, before_id):
    """Rick, 10 November (second round): a video that comes back from Annullato leaves its cover cancelled (it may
    have been cancelled on purpose), and a line in the history of the video says so. Returns the covers."""
    from plane.atlante.phases import _record, _state_name

    before, after = _state(before_id), _state(video.state_id)
    if before is None or before.group != "cancelled" or after is None or after.group == "cancelled":
        return []
    covers = [
        cover
        for cover in Issue.issue_objects.filter(
            parent=video, project_id=video.project_id, workspace_id=video.workspace_id, state__group="cancelled"
        ).select_related("project")
        if work_type(cover) == "copertina"
    ]
    for cover in covers:
        code = f"{cover.project.identifier}-{cover.sequence_id}"
        _record(
            video,
            _state_name(video),
            f"La copertina {code} resta annullata: riportala a mano se serve.",
            after_move=True,
        )
    return covers


def take_back(issue, before, after, closed_at_before, actor):
    """A return to where the task just was, within the time of "Annulla" and by the same person who moved it: the
    part done in `after` that the move had recorded ("Fatte oggi", "Chiusa da Davide") and, for a closing, the
    notices "Chiusa in Fatto" go away, so nothing counts it any more. A return by someone else is a move of its
    own: what the first one did stays, and the history has both (security reviewer, pezzo 7)."""
    since = timezone.now() - UNDO_WINDOW
    PartDone.objects.filter(
        issue=issue, from_state_id=after.id, to_state_id=before.id, created_at__gte=since, created_by=actor
    ).delete()
    if is_reopening(before, after) and closed_at_before and closed_at_before >= since:
        Notification.objects.filter(
            entity_identifier=issue.id,
            entity_name="issue",
            data__issue_activity__field="atlante_closed",
            triggered_by=actor,
            created_at__gte=closed_at_before - timedelta(seconds=5),
        ).delete()
