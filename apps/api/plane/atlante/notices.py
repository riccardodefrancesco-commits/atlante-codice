# Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""The notices of Atlante (compito 03, pezzo 5; docs/proposta-notifiche.md, "Chi riceve cosa"): only the useful ones,
in Italian. Every notice is a Plane notification with `data["atlante"] = {"kind", "client_id"}`, so the page can
group and filter them by type and by client.

Plane's own notices are cut at the source (`from_plane`, called by Plane's notification task): only the mentions in
a comment and "ti ha assegnato" stay; the comments, the moved deliveries, the late tasks and the client are made
here, for the people the table says."""

import html
import re
from contextlib import contextmanager
from contextvars import ContextVar

from crum import get_current_user
from django.db.models import Exists, OuterRef

from plane.atlante.services import effective_client_id
from plane.utils.exception_logger import log_exception
from plane.db.models import Notification, ProjectMember, State

# The types of the table "Chi riceve cosa", plus the closing in Fatto for who follows a task.
KINDS = (
    "tocca_a_te",
    "correzioni",
    "menzione",
    "da_guardare",
    "nessuna_correzione",
    "consegna_spostata",
    "in_ritardo",
    "commento",
    "da_assegnare",
    "cliente",
    "promemoria",
    "chiusa",
)

# The field of the activity of a notice -> its type.
FIELD_KIND = {
    "atlante_phase": "tocca_a_te",
    # The task enters a phase where who has it chooses a role of the task: "Scegli editor e urgenza" (pezzo 9).
    "atlante_choose_role": "tocca_a_te",
    "assignees": "tocca_a_te",
    "atlante_can_fix": "correzioni",
    "atlante_client_changes": "correzioni",
    "atlante_to_review": "da_guardare",
    "atlante_all_seen": "nessuna_correzione",
    "atlante_due_moved": "consegna_spostata",
    "atlante_after_publication": "consegna_spostata",
    "atlante_late": "in_ritardo",
    "atlante_comment": "commento",
    "atlante_to_assign": "da_assegnare",
    "atlante_client_reminder": "cliente",
    "atlante_silent_consent": "cliente",
    "atlante_client_late": "cliente",
    "atlante_client_approved": "cliente",
    "atlante_rule": "promemoria",
    "atlante_closed": "chiusa",
}

MENTIONED = "in_app:issue_activities:mentioned"
# A mention in a comment keeps only the id of the person: <mention-component entity_identifier="..."></...>.
# Both stop at the next "<": a comment made on purpose of many "<" never slows them down (zeta3-progetti#81).
MENTION = re.compile(
    r'<mention-component\b[^<>]*?\bentity_identifier="([0-9a-f-]{36})"[^<>]*>(?:\s*</mention-component>)?'
)
TAGS = re.compile(r"<[^<>]+>")
# A comment longer than this is read only up to here: the notices show the first words.
WORDS_LIMIT = 20_000

# Who follows a task is who pressed "Segui": Plane does not add people by itself any more (who touched, who is
# assigned, who is mentioned). Read by Plane's tasks (lines marked ATLANTE).
AUTO_FOLLOW = False


# People who get a more precise notice for the same move: no "Tocca a te" too (the client's changes: "Correzioni").
_QUIET = ContextVar("atlante_quiet_notices", default=frozenset())


@contextmanager
def instead_of_tocca_a_te(receivers):
    token = _QUIET.set(frozenset(str(member_id) for member_id in receivers if member_id))
    try:
        yield
    finally:
        _QUIET.reset(token)


# A whole project is being duplicated: its tasks are made without telling anybody, one by one (pezzo 8).
_SILENT = ContextVar("atlante_silent_notices", default=False)


@contextmanager
def without_notices():
    token = _SILENT.set(True)
    try:
        yield
    finally:
        _SILENT.reset(token)


def of_live_tasks(notices):
    """Only the notices of a task that is still there (prova del pezzo 9, segnalazione 1): when a task is deleted,
    in whatever way, its notices leave the Notifiche of everybody, the numbers and "Ti chiedono". They stay in the
    database, as everything Atlante takes away."""
    from plane.db.models import Issue  # here: Plane's models import the notices of Atlante

    alive = Issue.all_objects.filter(pk=OuterRef("entity_identifier"), deleted_at__isnull=True)
    return notices.filter(Exists(alive))


def role_chosen(issue_id, role):
    """A role of the task was chosen, the editor in Girato (Rick, 16 November 2026): "Scegli editor e urgenza" is done,
    so it leaves the Notifiche and the count of "Tocca a te" of who received it, read and archived (with "Avvisa anche",
    0.6, of everybody who received it). Only the notices that ask for that role, of that task."""
    from django.utils import timezone

    now = timezone.now()
    open_notices = Notification.objects.filter(
        entity_identifier=issue_id,
        entity_name="issue",
        archived_at__isnull=True,
        data__issue_activity__field="atlante_choose_role",
        data__issue_activity__old_value=role,
    )
    open_notices.filter(read_at__isnull=True).update(read_at=now)
    return open_notices.update(archived_at=now)


def kind_of(field, sender=""):
    if sender == MENTIONED:
        return "menzione"
    return FIELD_KIND.get(field)


def tag(issue, kind):
    client_id = effective_client_id(issue)
    return {"kind": kind, "client_id": str(client_id) if client_id else None}


def _mover():
    user = get_current_user()
    return user if user is not None and not user.is_anonymous else None


def notify(issue, receivers, field, value, text, actor=None, extra=None):
    """Notices for `receivers` (member ids) about `issue`. Not to who did it: they already know. `actor` is the
    person who did it (their photo in the list); without one, Atlante. `extra` goes into the activity of the
    notice (for a comment, its id: the sheet opens on it)."""
    from plane.atlante.phases import automation_user  # here: phases uses this module

    if _SILENT.get():
        return []
    mover = _mover()
    # Ids compared as text: some callers pass them as text and some as UUID, and a text never equals a UUID. Who
    # recorded "Chiedi modifiche" got the notice of their own action that way (Rick, 11 November).
    skip = {str(person.id) for person in (mover, actor) if getattr(person, "id", None)}
    receivers = list(dict.fromkeys(str(member_id) for member_id in receivers if member_id))
    receivers = [member_id for member_id in receivers if member_id not in skip]
    if field in ("atlante_phase", "atlante_choose_role"):
        receivers = [member_id for member_id in receivers if str(member_id) not in _QUIET.get()]
    # Only who is still an active member of the project: a person taken out keeps their "Segui" and their old
    # comments, but gets no notices any more, as with Plane's own (zeta3-progetti#81, the security reviewer).
    active = {
        str(member_id)
        for member_id in ProjectMember.objects.filter(
            project_id=issue.project_id, is_active=True, member_id__in=receivers
        ).values_list("member_id", flat=True)
    }
    receivers = [member_id for member_id in receivers if str(member_id) in active]
    if not receivers:
        return []
    by = actor or automation_user()
    project = issue.project
    state = State.all_state_objects.filter(pk=issue.state_id).values("name", "group").first() or {}
    atlante = tag(issue, FIELD_KIND.get(field, "promemoria"))
    activity = {
        "id": None,
        "verb": "updated",
        "field": field,
        "actor": str(by.id),
        "new_value": value,
        "old_value": "",
        "issue_comment": "",
        "old_identifier": None,
        "new_identifier": None,
        **(extra or {}),
    }
    return Notification.objects.bulk_create(
        [
            Notification(
                workspace_id=issue.workspace_id,
                project_id=issue.project_id,
                receiver_id=member_id,
                triggered_by=by,
                sender="in_app:issue_activities:assigned",
                entity_identifier=issue.id,
                entity_name="issue",
                title=text,
                data={
                    "issue": {
                        "id": str(issue.id),
                        "name": issue.name,
                        "identifier": project.identifier,
                        "sequence_id": issue.sequence_id,
                        "state_name": state.get("name"),
                        "state_group": state.get("group"),
                    },
                    "issue_activity": activity,
                    "atlante": atlante,
                },
            )
            for member_id in receivers
        ]
    )


# Plane's notices --------------------------------------------------------------------------------------------------


def _activity(notification):
    return (notification.data or {}).get("issue_activity") or {}


def from_plane(issue, notifications, email_logs, activities=None, actor_id=None):
    """Called by Plane's notification task before it saves (one line, marked ATLANTE). Of Plane's notices only the
    mentions in a comment and "ti ha assegnato" to the person assigned stay, tagged; the rest is in the history of
    the task, and the comments are told by Atlante (`comment_notices`). No mails until the 0.9.

    Plane tells only who follows a task, and since the pezzo 5 nobody follows one without pressing "Segui": so the
    person someone else assigns ("Assegna" in the Home, the field Esecutore of the sheet) got nothing at all (test
    of 10 November). With `activities`, the lines Plane has just written in the history, and `actor_id`, who did it,
    "ti ha assegnato" is made here for every person added who does not have it already."""
    if issue is None:  # the task is gone: nothing to tell
        return [], []
    kept = []
    for notification in notifications:
        activity = _activity(notification)
        field = activity.get("field")
        if notification.sender == MENTIONED and field == "comment":
            kind = "menzione"
        elif field == "assignees" and str(activity.get("new_identifier")) == str(notification.receiver_id):
            kind = "tocca_a_te"
        else:
            continue
        notification.data = {**(notification.data or {}), "atlante": tag(issue, kind)}
        kept.append(notification)
    told = {
        str(notification.receiver_id) for notification in kept if _activity(notification).get("field") == "assignees"
    }
    try:
        assigned(issue, activities, actor_id, told)
    except Exception as error:  # never at the price of Plane's own notices, the mentions (security reviewer)
        log_exception(error)
    return kept, []


def assigned(issue, activities, actor_id, told=()):
    """ "<Chi> ti ha assegnato <task>" (type "Tocca a te", counted in "Ti chiedono") to every person the lines
    `activities` of Plane's history add as executor, but who did it and who is in `told` already. Only to the
    people of the team of the project, never to a guest or to who is no more in it, and only for the lines of this
    task (security reviewer, 10 November)."""
    from plane.atlante.phases import person_name, team_members
    from plane.db.models import User

    actor = User.objects.filter(pk=actor_id).first() if actor_id else None
    if actor is None:
        return []
    made = []
    for activity in activities or ():
        receiver = activity.get("new_identifier")
        of_issue = activity.get("issue") or (activity.get("issue_detail") or {}).get("id")
        if activity.get("field") != "assignees" or not receiver or str(of_issue) != str(issue.id):
            continue
        receiver = str(receiver)
        if receiver in told or receiver == str(actor.id) or not team_members(issue.project_id, [receiver]):
            continue
        told = {*told, receiver}
        made += notify(
            issue,
            [receiver],
            "assignees",
            activity.get("new_value") or "",
            f"{person_name(actor)} ti ha assegnato {issue.name}.",
            actor=actor,
            extra={"id": str(activity.get("id")) if activity.get("id") else None, "new_identifier": receiver},
        )
    return made


# The notices made by Atlante --------------------------------------------------------------------------------------


def mentioned_names(ids, workspace_id):
    """The full names of the people mentioned, only among the active members of the workspace: a mention of someone
    from elsewhere stays without a name (the security reviewer, 4 November)."""
    from plane.atlante.phases import person_name
    from plane.db.models import User

    if not ids:
        return {}
    people = User.objects.filter(
        id__in=ids, member_workspace__workspace_id=workspace_id, member_workspace__is_active=True
    ).distinct()
    return {str(user.id): person_name(user) for user in people}


def comment_words(comment_html, workspace_id):
    """The words of a comment as the sheet shows them, with "@Virginia Prova" where someone is mentioned: without,
    "Ciao @Virginia Prova controlli tu?" read "Ciao controlli tu?" (Rick's test of the pezzo 5)."""
    text = str(comment_html or "")[:WORDS_LIMIT]
    names = mentioned_names(set(MENTION.findall(text)), workspace_id)
    text = MENTION.sub(lambda found: f" @{names[found.group(1)]} " if found.group(1) in names else " ", text)
    return " ".join(html.unescape(TAGS.sub(" ", text)).split())


def comment_notices(comment):
    """A comment (docs/proposta-notifiche.md, "Commento"): to who executes now, the responsible, who follows the
    task and who already wrote there. Not to the author, not to who is mentioned (they get the mention)."""
    from plane.atlante.phases import _current_executors, responsible
    from plane.db.models import IssueComment, IssueSubscriber

    issue = comment.issue
    receivers = [*_current_executors(issue), responsible(issue)[0]]
    receivers += IssueSubscriber.objects.filter(issue=issue).values_list("subscriber_id", flat=True)
    receivers += (
        IssueComment.objects.filter(issue=issue).exclude(pk=comment.pk).values_list("actor_id", flat=True).distinct()
    )
    from plane.bgtasks.notification_task import extract_comment_mentions

    mentioned = {str(member_id) for member_id in extract_comment_mentions(comment.comment_html or "")}
    receivers = [member_id for member_id in receivers if member_id and str(member_id) not in mentioned]
    text = comment_words(comment.comment_html, comment.workspace_id) or (comment.comment_stripped or "").strip()
    return notify(
        issue,
        receivers,
        "atlante_comment",
        text[:200],
        text,
        actor=comment.actor,
        extra={"issue_comment": text, "new_identifier": str(comment.id)},
    )


def client_name(issue):
    from plane.atlante.models import Client

    client_id = effective_client_id(issue)
    return Client.objects.filter(pk=client_id).values_list("name", flat=True).first() if client_id else None


def client_decided(issue, approval, approved, changes_text):
    """The client's answer (approvals.decide): the changes to who corrects, "Correzioni"; the yes to the
    responsible, "Il cliente". Called after the task moved: who corrects gets no "Tocca a te" too."""
    from plane.atlante.phases import responsible
    from plane.atlante.reviews import fixers_of_changes

    client = client_name(issue) or "Il cliente"
    if approved:
        notify(issue, [responsible(issue)[0]], "atlante_client_approved", "", f"{client} ha approvato {issue.name}.")
        return
    notify(
        issue,
        list(fixers_of_changes(issue, approval)),
        "atlante_client_changes",
        changes_text,
        f"{client} ha chiesto modifiche su {issue.name}: {changes_text}.",
    )


def delivery_moved(issue):
    """Someone else moved the delivery of a task: to who executes it now (Atlante's rules change it without a save,
    so they do not count)."""
    from plane.atlante.phases import _current_executors

    actor = _mover()
    if actor is None or getattr(actor, "is_bot", False) or issue.target_date is None:
        return []
    name = actor.first_name or actor.display_name
    return notify(
        issue,
        list(_current_executors(issue)),
        "atlante_due_moved",
        issue.target_date.isoformat() if hasattr(issue.target_date, "isoformat") else str(issue.target_date),
        f"{name} ha spostato la consegna di {issue.name}.",
        actor=actor,
    )


def closed_for_followers(issue):
    """Closed in Fatto: to who follows the task ("Segui") without a part in it."""
    from plane.atlante.phases import _current_executors
    from plane.db.models import IssueSubscriber

    state = State.all_state_objects.filter(pk=issue.state_id).values_list("group", flat=True).first()
    if state != "completed":
        return []
    actor = _mover()
    doers = {str(member_id) for member_id in _current_executors(issue)}
    followers = [
        member_id
        for member_id in IssueSubscriber.objects.filter(issue=issue).values_list("subscriber_id", flat=True)
        if str(member_id) not in doers
    ]
    name = (actor.first_name or actor.display_name) if actor else "Atlante"
    return notify(issue, followers, "atlante_closed", "", f"{name} ha chiuso {issue.name}.", actor=actor)
