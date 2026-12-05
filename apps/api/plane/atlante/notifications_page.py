# Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""The page Notifiche (screen 13, compito 03 pezzo 5; docs/proposta-notifiche.md, "Come si vedono"): the notices of a
person, each with its sentence in Italian (the title of the task in bold), the client, the project, when, and where
the task opens. The same sentences are in the Home, panel "Ti chiedono"."""

import re
from datetime import date, datetime, timedelta

from django.db.models import Q
from django.db.models.fields.json import KT
from django.db.models.functions import TruncDate
from django.utils import timezone

from plane.atlante.models import Client, IssueClient, ProjectClient
from plane.atlante.my_work import ROME, day_label, when_text
from plane.atlante.notices import KINDS, comment_words, kind_of, of_live_tasks
from plane.atlante.project_templates import CHOOSE_SENTENCES
from plane.db.models import Notification, Project

# Newest first. Notices with the same moment (the ones of a row that came back together before the fix of the
# segnalazione D) in the order they were made, so a row shows its last one.
NEWEST = ("-created_at", KT("data__atlante__made_at").desc(nulls_last=True))

LIMIT = 300
TAGS = re.compile(r"<[^<>]+>")  # stops at the next "<": never slow on a comment made on purpose


def _a(name):
    """ "ad Alfa Biscotti", "a Beta Moda"."""
    return f"ad {name}" if name[:1] in "aA" else f"a {name}"


def _excerpt(text, size=90):
    text = " ".join(TAGS.sub(" ", str(text or "")).split())
    return text if len(text) <= size else text[: size - 1].rstrip() + "…"


def _late_since(due_text, created_day):
    try:
        due = date.fromisoformat(due_text)
    except (TypeError, ValueError):
        return ""
    if due == created_day - timedelta(days=1):
        return " da ieri"
    return f" da {day_label(due)}"


def _comment_text(activity, workspace_id):
    """The words of the comment, with the names of who is mentioned: in the notice, or in the history of the task
    (Plane's mentions keep only the id). Only the names of the people of the notice's workspace."""
    from plane.db.models import IssueActivity, IssueComment

    html = activity.get("new_value")
    text = activity.get("issue_comment") or comment_words(html if html != "None" else "", workspace_id)
    if not text and activity.get("id"):
        comment_id = IssueActivity.objects.filter(pk=activity["id"]).values_list("issue_comment_id", flat=True).first()
        comment_html = IssueComment.objects.filter(pk=comment_id).values_list("comment_html", flat=True).first()
        text = comment_words(comment_html, workspace_id)
    return text


def _role_of(title):
    match = re.search(r"ruolo ([^:,(.]+)", title or "")
    return match.group(1).strip() if match else ""


def sentence(notification, kind, actor_name, client):
    """The sentence as pieces: [(text, None), (title of the task, "b"), ...], as the Home writes them."""
    data = notification.data or {}
    activity = data.get("issue_activity") or {}
    field = activity.get("field")
    value = activity.get("new_value") or ""
    task = ((data.get("issue") or {}).get("name") or "", "b")
    client = client or "Il cliente"
    created = notification.created_at.astimezone(ROME).date()
    if kind == "menzione":
        excerpt = _excerpt(_comment_text(activity, notification.workspace_id))
        return [(f"{actor_name} ti ha scritto in ", None), task, (f": «{excerpt}»" if excerpt else "", None)]
    if kind == "commento":
        excerpt = _excerpt(activity.get("issue_comment") or value)
        return [(f"{actor_name} ha commentato ", None), task, (f": «{excerpt}»" if excerpt else "", None)]
    if kind == "tocca_a_te":
        if field == "assignees":
            return [(f"{actor_name} ti ha assegnato ", None), task, (".", None)]
        if field == "atlante_choose_role":
            # In "Girato" the lead videomaker chooses the editor and the urgency (pezzo 9).
            what = CHOOSE_SENTENCES.get(activity.get("old_value") or "", "Tocca a te")
            return [(f"{what}: ", None), task, (f", fase {value}." if value else ".", None)]
        return [("Tocca a te: ", None), task, (f", fase {value}." if value else ".", None)]
    if kind == "correzioni":
        if field == "atlante_client_changes":
            return [(f"{client} ha chiesto modifiche su ", None), task, (f": {value}." if value else ".", None)]
        return [("Puoi correggere ", None), task, (f": {value}." if value else ".", None)]
    if kind == "da_guardare":
        return [("Da guardare: ", None), task, (f" è in {value}." if value else ".", None)]
    if kind == "nessuna_correzione":
        return [("Hanno guardato tutti, nessuna correzione: ", None), task, (" può andare avanti.", None)]
    if kind == "consegna_spostata":
        if field == "atlante_after_publication":
            return [("La consegna di ", None), task, (f" è dopo la Pubblicazione del {value}.", None)]
        try:
            moved_to = day_label(date.fromisoformat(value))
        except ValueError:
            moved_to = value
        return [(f"{actor_name} ha spostato la consegna di ", None), task, (f" a {moved_to}.", None)]
    if kind == "in_ritardo":
        return [("", None), task, (f" è in ritardo{_late_since(value, created)}.", None)]
    if kind == "da_assegnare":
        role = _role_of(notification.title)
        missing = f" e nel progetto nessuno ha il ruolo {role}" if role else ""
        return [("Da assegnare: ", None), task, (f" è in {value}{missing}." if value else ".", None)]
    if kind == "cliente":
        if field == "atlante_client_approved":
            return [(f"{client} ha approvato ", None), task, (".", None)]
        if field == "atlante_silent_consent":
            return [("Silenzio-assenso da confermare: ", None), task, (".", None)]
        if field == "atlante_client_late":
            return [(f"Serve ancora il sì di {client}: ", None), task, (".", None)]
        return [(f"Oggi va ricordato {_a(client)}: ", None), task, (".", None)]
    if kind == "chiusa":
        return [(f"{actor_name} ha chiuso ", None), task, (".", None)]
    return [("Promemoria: ", None), task, (f", {value}." if value else ".", None)]


def section_of(kind, notification):
    """Where the task opens: Revisioni, the comment, Dettagli."""
    activity = (notification.data or {}).get("issue_activity") or {}
    if kind in ("da_guardare", "correzioni", "nessuna_correzione"):
        return {"section": "revisioni"}
    if kind in ("menzione", "commento"):
        return {"section": "commenti", "comment_id": activity.get("new_identifier")}
    if kind == "consegna_spostata":
        return {"section": "consegna"}  # the box at the top: Fase, Urgenza, Consegna
    return {}


def _until(moment):
    local = moment.astimezone(ROME)
    return f"Fino a {day_label(local.date())} alle {local.hour}:{local.minute:02d}"


def _clients_of(notifications):
    """{issue id: (client id, name)}, from the tag of the notice, otherwise from the task or its project."""
    tagged = {n.entity_identifier: ((n.data or {}).get("atlante") or {}).get("client_id") for n in notifications}
    issue_ids = [issue_id for issue_id, client_id in tagged.items() if not client_id and issue_id]
    own = dict(IssueClient.objects.filter(issue_id__in=issue_ids).values_list("issue_id", "client_id"))
    by_project = dict(
        ProjectClient.objects.filter(project_id__in={n.project_id for n in notifications}).values_list(
            "project_id", "client_id"
        )
    )
    result = {}
    for n in notifications:
        client_id = tagged.get(n.entity_identifier) or own.get(n.entity_identifier) or by_project.get(n.project_id)
        result[n.id] = str(client_id) if client_id else None
    names = dict(Client.objects.filter(pk__in={c for c in result.values() if c}).values_list("id", "name"))
    return result, {str(client_id): name for client_id, name in names.items()}


def kind_of_notification(notification):
    data = notification.data or {}
    tagged = (data.get("atlante") or {}).get("kind")
    if tagged:
        return tagged
    activity = data.get("issue_activity") or {}
    if activity.get("field") == "assignees" and str(activity.get("new_identifier")) == str(notification.receiver_id):
        return "tocca_a_te"
    return kind_of(activity.get("field"), notification.sender)


def row_of(notification, kind, client_id, client_name, projects, day):
    actor = notification.triggered_by
    by_atlante = actor is None or actor.is_bot
    actor_name = "Atlante" if by_atlante else (actor.first_name or actor.display_name)
    data = notification.data or {}
    issue = data.get("issue") or {}
    project = projects.get(notification.project_id)
    return {
        "id": str(notification.id),
        "kind": kind,
        "field": (data.get("issue_activity") or {}).get("field"),
        "text": sentence(notification, kind, actor_name, client_name),
        "actor": None if by_atlante else {"id": str(actor.id), "name": actor_name, "avatar_url": actor.avatar_url},
        "client_id": client_id,
        "project": {"id": str(project.id), "name": project.name, "identifier": project.identifier} if project else None,
        "issue": {"id": issue.get("id"), "name": issue.get("name"), "sequence_id": issue.get("sequence_id")},
        "created_at": notification.created_at.isoformat(),
        "day": notification.created_at.astimezone(ROME).date().isoformat(),
        "when": when_text(notification.created_at, day),
        "read": notification.read_at is not None,
        "archived": notification.archived_at is not None,
        "snoozed_till": notification.snoozed_till.isoformat() if notification.snoozed_till else None,
        "until": _until(notification.snoozed_till) if notification.snoozed_till else None,
        "open": section_of(kind, notification),
    }


def _made_at(notice):
    """When the notice was really made: a notice that already came back once has the moment of its return as
    created_at, and the moment it was made in data.atlante.made_at (prova del pezzo 7, segnalazione C)."""
    made = ((notice.data or {}).get("atlante") or {}).get("made_at")
    try:
        return datetime.fromisoformat(made) if made else notice.created_at
    except (TypeError, ValueError):
        return notice.created_at


def wake_up(workspace, user, now=None):
    """The notices put off whose time has come are back, as new ones (Rick, 5 November 2026; riprova del pezzo 6): at
    the moment they come back, so at the top among the ones of that day, unread, with the dot, counted in the numbers
    of the entry Notifiche and of the tabs. Whatever the time chosen. The moment the notice was made stays in
    data.atlante.made_at. Called by everything that shows or counts the notices; a second call finds nothing."""
    now = now or timezone.now()
    back = Notification.objects.filter(workspace=workspace, receiver=user, entity_name="issue", snoozed_till__lte=now)
    due = back.filter(archived_at__isnull=True).only("id", "data", "created_at", "snoozed_till", "read_at")
    # Never earlier than it was made: Plane's address also takes a day already gone (security reviewer, giro 3).
    when = {notice.pk: max(notice.created_at, notice.snoozed_till) for notice in due}
    last = None
    # The notices of a row are put off together and come back at the same moment: one microsecond apart, in the
    # order they were made, so the row still shows the last one, as before (segnalazione D, riprova breve del pezzo 6).
    for notice in sorted(due, key=lambda n: (when[n.pk], _made_at(n))):
        data = dict(notice.data or {})
        atlante = dict(data.get("atlante") or {})
        atlante.setdefault("made_at", notice.created_at.isoformat())
        data["atlante"] = atlante
        moment = when[notice.pk] if last is None or when[notice.pk] > last else last + timedelta(microseconds=1)
        last = moment
        # Only if nothing changed it in the meantime: woken up by another page, read or archived by the person, whose
        # choice stays (security reviewer, giro 3).
        Notification.objects.filter(
            pk=notice.pk, snoozed_till=notice.snoozed_till, read_at=notice.read_at, archived_at__isnull=True
        ).update(created_at=moment, read_at=None, snoozed_till=None, data=data)
    # An archived notice stays archived, and one changed in the meantime stays as it is: they only stop being put off.
    back.update(snoozed_till=None)


def _listed(workspace, user, now):
    """The notices of the list: with their type, of a task that is still there, not archived, not put off."""
    tagged = of_live_tasks(
        Notification.objects.filter(workspace=workspace, receiver=user, entity_name="issue").filter(
            Q(data__atlante__has_key="kind")
        )
    )
    listed = tagged.filter(archived_at__isnull=True).filter(Q(snoozed_till__isnull=True) | Q(snoozed_till__lte=now))
    return tagged, listed


def _rows(notices):
    """How many rows of the list: one per task and per day, as the page groups them."""
    return (
        notices.annotate(row_day=TruncDate("created_at", tzinfo=ROME))
        .values("entity_identifier", "row_day")
        .distinct()
        .count()
    )


def unread_counts(workspace, user, wake=True):
    """The numbers of the tabs and of the entry Notifiche: the unread rows, not the notices (Rick, 4 November): a row
    with three comments counts one, as the eye sees it. `wake` False when the notices put off are already back."""
    now = timezone.now()
    if wake:
        wake_up(workspace, user, now)
    _, listed = _listed(workspace, user, now)
    unread = listed.filter(read_at__isnull=True)
    return {"tutte": _rows(unread), "menzioni": _rows(unread.filter(data__atlante__kind="menzione"))}


def notifications_payload(workspace, user, day, tab="tutte", state="", clients=(), kinds=()):
    """The page: `tab` "tutte" or "menzioni"; `state` "" (the list), "non_lette", "rimandate" or "archiviate";
    `clients` and `kinds` to filter. With the numbers of the unread notices of the two tabs and what can be chosen in
    the filters."""
    now = timezone.now()
    # A notice put off comes back at its time, as a new one: in the list, and for Plane's counter too.
    wake_up(workspace, user, now)
    tagged, listed = _listed(workspace, user, now)
    unread = listed.filter(read_at__isnull=True)
    counts = unread_counts(workspace, user, wake=False)

    if state == "archiviate":
        chosen = tagged.filter(archived_at__isnull=False)
    elif state == "rimandate":
        chosen = tagged.filter(archived_at__isnull=True, snoozed_till__gt=now)
    elif state == "non_lette":
        chosen = unread
    else:
        chosen = listed
    if tab == "menzioni":
        chosen = chosen.filter(data__atlante__kind="menzione")
    present = list(chosen.select_related("triggered_by").order_by(*NEWEST)[:LIMIT])
    client_of, client_names = _clients_of(present)
    # The choices of the filters come from all the person's notices, not only the ones of this view: with
    # Archiviate or Rimandate on, Cliente and Tipo di avviso are still there (Rick's test of the pezzo 5).
    everything = list(tagged.order_by("-created_at")[:LIMIT])
    all_clients, all_names = _clients_of(everything)
    client_names = {**all_names, **client_names}
    options_clients = sorted({c for c in all_clients.values() if c}, key=lambda c: client_names.get(c, ""))
    options_kinds = [kind for kind in KINDS if any(kind_of_notification(n) == kind for n in everything)]
    if clients:
        present = [n for n in present if client_of.get(n.id) in set(clients)]
    if kinds:
        present = [n for n in present if kind_of_notification(n) in set(kinds)]
    projects = {p.id: p for p in Project.objects.filter(pk__in={n.project_id for n in present})}
    rows = [
        row_of(n, kind_of_notification(n), client_of.get(n.id), client_names.get(client_of.get(n.id)), projects, day)
        for n in present
    ]
    return {
        "today": day.isoformat(),
        "counts": counts,
        "clients": options_clients,
        "kinds": options_kinds,
        "rows": rows,
    }


def mark_all_read(workspace, user, tab="tutte", ids=None):
    """ "Segna tutte come lette": the notices of the list (of the tab), not the archived or put off ones. With `ids`,
    only those: the notices of one row, opened or marked (always the person's own)."""
    now = timezone.now()
    unread = Notification.objects.filter(workspace=workspace, receiver=user, entity_name="issue", read_at__isnull=True)
    if ids is not None:
        return unread.filter(pk__in=ids).update(read_at=now)
    unread = unread.filter(archived_at__isnull=True).filter(Q(snoozed_till__isnull=True) | Q(snoozed_till__lte=now))
    if tab == "menzioni":
        unread = unread.filter(data__atlante__kind="menzione")
    return unread.update(read_at=now)
