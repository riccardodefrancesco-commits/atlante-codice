# Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Assaggio F: the client's approval inside the task (Condizioni Generali 3.0, articles 8.2 and 9.1;
docs/specifica/08-fasi-dei-contenuti.md, section 2; design system, table 15).

Until the portal (release 0.10), as decided by Rick on 22 October:
- a task that enters a phase where the work waits for the client is "ready to send"; the 15 calendar
  days start when someone in the team presses "Inviato al cliente". The day of sending does not
  count: sent on 20 October, the client has until 4 November included. The reminder is the twelfth day;
- "Approva" takes the task to the next phase; "Chiedi modifiche" takes it back to the production phase
  with the same urgency, and the revision round goes up if it is a full round (file _2), not a micro
  fix. The rounds included are those of the client's contract; the others are paid. A round is a request
  for changes: with 2 rounds included the client asks twice for free, the third request is the first paid
  (Rick, 10 November; before, the first version counted as round 1 and the second request was already paid);
- from the sixteenth day the content is approved by silent consent, but Atlante does not approve by
  itself: it shows "Silenzio-assenso da confermare" and a person confirms it. The presentations of
  strategy, brand and site need an explicit yes: the task stays where it is;
- the whole team of the project records the client's answer; the history says who did.
"""

from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from plane.atlante.models import Client, ClientApproval, Correction, PhaseBinding
from plane.atlante.phases import (
    _covers_follow,
    _notify,
    _record,
    _set_deadline,
    _state_name,
    person_name,
    phase_of,
    responsible,
    today,
    with_article,
    work_type,
)
from plane.atlante.notices import client_decided, instead_of_tocca_a_te
from plane.atlante.services import effective_client_id
from plane.db.models import Issue, State

ANSWER_DAYS, REMINDER_DAY = 15, 12
DEFAULT_ROUNDS = 2  # a task without client: the usual contract
OPEN = (ClientApproval.READY, ClientApproval.WAITING)


def client_of(issue):
    client_id = effective_client_id(issue)
    return Client.objects.filter(pk=client_id).first() if client_id else None


def included_rounds(issue):
    client = client_of(issue)
    return client.included_revisions if client else DEFAULT_ROUNDS


def used_rounds(issue):
    """The full revision rounds the client asked: the requests for changes that count (not the micro fixes)."""
    return ClientApproval.objects.filter(issue=issue, status=ClientApproval.CHANGES, counts_round=True).count()


def rounds_word(count):
    """ "1 giro", "2 giri": singular and plural always right."""
    return "nessun giro" if count == 0 else "1 giro" if count == 1 else f"{count} giri"


def round_of_included(number, included):
    """ "1 di 2 inclusi", "1 di 1 incluso"."""
    return f"{number} di {included} {'incluso' if included == 1 else 'inclusi'}"


def open_approval(issue):
    """The approval of the task that is ready to send or waits for the client, if any."""
    return ClientApproval.objects.filter(issue=issue, status__in=OPEN).first()


def silent_consent_due(approval, day=None):
    """The client did not answer in time: silent consent, to be confirmed by a person (not for an
    explicit yes)."""
    day = day or today()
    return approval.status == ClientApproval.WAITING and not approval.consent and day > approval.due_on


def phase_entered(issue, phase):
    """Called for every new phase of a task: what was open elsewhere is passed; a phase where the work
    waits for the client makes it ready to send."""
    ClientApproval.objects.filter(issue=issue, status__in=OPEN).exclude(state_id=issue.state_id).update(
        status=ClientApproval.PASSED
    )
    if phase is None or phase.back is None or open_approval(issue) is not None:
        return None
    return ClientApproval.objects.create(
        issue=issue,
        state_id=issue.state_id,
        phase=phase.key,
        consent=phase.consent,
        round=used_rounds(issue) + 1,
    )


def answer_days(sent):
    """(reminder day, last day included) for a work sent on `sent`: the day of sending does not count.
    Sent on 20 October: reminder on 1 November, the client has until 4 November included."""
    return sent + timedelta(days=REMINDER_DAY), sent + timedelta(days=ANSWER_DAYS)


def send(issue, approval, user):
    """ "Inviato al cliente": the 15 days start, from the day after."""
    sent = today()
    approval.status = ClientApproval.WAITING
    approval.sent_on = sent
    approval.sent_by = user
    approval.reminder_on, approval.due_on = answer_days(sent)
    approval.save()
    if approval.consent:
        until = "serve il suo sì, senza silenzio-assenso"
    else:
        until = f"ha tempo fino {with_article('al', approval.due_on)} compreso per rispondere"
    # The delivery of a client's phase is the client's last day: it counts from the sending, not from the day the
    # task entered the phase (decision of 22 October; rules reviewer, 9 November, point 4). Otherwise the task
    # would be "in ritardo" while the client still has days.
    moved = ""
    if issue.target_date != approval.due_on:
        _set_deadline(issue, approval.due_on)
        moved = f" La consegna passa {with_article('al', approval.due_on)}: i {ANSWER_DAYS} giorni contano dall'invio."
    _record(issue, _state_name(issue), f"Inviato al cliente da {person_name(user)}: {until}.{moved}", actor=user)
    if moved:
        _covers_follow(issue)
    return approval


def _target_state(issue, template, phase, approved):
    """Approved: the next phase of the template (a cover is done). Changes: the production phase."""
    keys = [item.key for item in template.phases]
    cover = work_type(issue) == "copertina"
    if approved:
        key = "fatto" if cover else keys[keys.index(phase.key) + 1]
    else:
        key = template.cover_phase if cover and template.cover_phase else phase.back
    binding = PhaseBinding.objects.filter(
        project_id=issue.project_id, phase=key, state__deleted_at__isnull=True
    ).first()
    return State.objects.filter(pk=binding.state_id).first() if binding else None


def approval_target_name(issue, approval):
    """The name of the phase the task goes to if the client approves."""
    template, phase = phase_of(approval.state_id)
    target = _target_state(issue, template, phase, True) if phase else None
    return target.name if target else None


def decide(issue, approval, *, approved, user, note="", counts=True, silent=False, corrections=()):
    """The client's answer, or the silent consent confirmed by a person: the task moves on, or goes
    back, by itself. With the changes, the corrections the client asked: rows with a tick in the Revisioni
    section, as (text, reference, attachment asset) already checked. Returns the approval."""
    template, phase = phase_of(approval.state_id)
    target = _target_state(issue, template, phase, approved) if phase else None
    # The client answered after the 15 days, before anybody confirmed the silent consent: the changes can still be
    # recorded, as a usual round, and the history says when they came (Rick, 10 November). After the confirmation
    # the task has moved on and nothing is open any more.
    after_the_days = not approved and silent_consent_due(approval)
    with transaction.atomic():
        approval.status = (
            ClientApproval.AUTO_APPROVED if silent else ClientApproval.APPROVED if approved else ClientApproval.CHANGES
        )
        approval.decided_at = timezone.now()
        approval.decided_by = user
        approval.next_state = target
        if not approved:
            approval.note = note.strip()
            approval.counts_round = counts
        approval.save()
        for text, reference, asset in corrections if not approved else ():
            row = Correction(issue=issue, approval=approval, text=text, reference=reference, attachment=asset)
            row.created_by = user
            row.save()
        where = f" La task passa alla fase {target.name}." if target else ""
        if silent:
            text = (
                f"Approvata per silenzio-assenso: sono passati {ANSWER_DAYS} giorni dall'invio senza risposta del "
                f"cliente (articolo 9.1 delle Condizioni Generali). Confermata da {person_name(user)}.{where}"
            )
        elif approved:
            text = f"Approvata dal cliente, registrato da {person_name(user)}.{where}"
        else:
            included, used = included_rounds(issue), used_rounds(issue)
            asked = f": «{approval.note}»" if approval.note else ""
            if not counts:
                rounds, changes = "Micro correzione: il giro non conta.", "micro correzione"
            elif used <= included:  # `used` already counts this request
                rounds = f"Comincia il giro di revisione {round_of_included(used, included)}."
                # The same words as the history and the section (test of 10 November: it said "revisione 2 di 2
                # incluse").
                changes = f"giro di revisione {round_of_included(used, included)}"
            else:
                # Rick, 11 November: the paid rounds are numbered, "giro extra 1", "giro extra 2".
                extra = used - included
                rounds = (
                    f"Comincia il giro extra {extra}, a pagamento: il contratto comprende {rounds_word(included)}."
                )
                changes = f"giro extra {extra}, a pagamento"
            back = f" La task torna alla fase {target.name} con la stessa urgenza." if target else ""
            listed = f" Le correzioni sono {len(corrections)}." if corrections else ""
            late = ""
            if after_the_days:
                late = (
                    f" La richiesta è arrivata dopo i {ANSWER_DAYS} giorni, "
                    "prima che il silenzio-assenso fosse confermato."
                )
            text = (
                f"Il cliente ha chiesto modifiche{asked}, registrato da {person_name(user)}.{late} "
                f"{rounds}{listed}{back}"
            )
        _record(issue, _state_name(issue), text, actor=user)
        quiet = () if approved or target is None else list(fixers_of_changes_after(issue, approval))
        with instead_of_tocca_a_te(quiet):
            if target is not None:
                issue.state = target
                issue.save()
        if not silent:  # the silent consent is confirmed by the responsible: nothing to tell
            client_decided(issue, approval, approved, "" if approved else changes)
    return approval


def fixers_of_changes_after(issue, approval):
    """Who will correct, as reviews.fixers_of_changes says once the task is back."""
    from plane.atlante.reviews import fixers_of_changes

    return fixers_of_changes(issue, approval)


def daily(day=None, workspace_id=None):
    """Every morning: the reminder of the twelfth day and, from the sixteenth, the notice to the
    responsible person: silent consent to confirm, or an explicit yes that is late. Atlante never
    approves by itself. Returns what it did, for the log. With workspace_id, only that workspace
    (the mornings of invented data being prepared). Archived projects are skipped, as the automatic rules
    and the monthly report do: an archived round of the online trial stays as it was."""
    day = day or today()
    done = {"reminders": 0, "to_confirm": 0, "late": 0}
    waiting = ClientApproval.objects.filter(status=ClientApproval.WAITING, issue__project__archived_at__isnull=True)
    if workspace_id is not None:
        waiting = waiting.filter(issue__workspace_id=workspace_id)
    for approval in waiting:
        issue = Issue.issue_objects.filter(pk=approval.issue_id).first()
        if issue is None:
            continue
        member, _ = responsible(issue)
        if day > approval.due_on:
            if approval.late_notice_at is not None:
                continue
            approval.late_notice_at = timezone.now()
            approval.save(update_fields=["late_notice_at", "updated_at"])
            if approval.consent:
                text = (
                    f"Sono passati {ANSWER_DAYS} giorni senza risposta: per questo lavoro serve il sì del cliente, "
                    "la task resta ferma. Va sollecitato il cliente."
                )
                field, key = "atlante_client_late", "late"
            else:
                text = (
                    f"Sono passati {ANSWER_DAYS} giorni senza risposta del cliente: silenzio-assenso da confermare "
                    "(articolo 9.1)."
                )
                field, key = "atlante_silent_consent", "to_confirm"
            _record(issue, _state_name(issue), text)
            _notify(issue, [member], field, _state_name(issue), text)
            done[key] += 1
        elif day >= approval.reminder_on and approval.reminded_at is None:
            approval.reminded_at = timezone.now()
            approval.save(update_fields=["reminded_at", "updated_at"])
            if approval.consent:
                text = (
                    "Giorno del promemoria: va ricordato al cliente. "
                    "Serve il suo sì: senza risposta la task resta ferma."
                )
            else:
                due = with_article("il", approval.due_on)
                after = with_article("dal", approval.due_on + timedelta(days=1))
                text = (
                    f"Giorno del promemoria: va ricordato al cliente. Se non risponde entro {due}, {after} "
                    "il lavoro si considera approvato (articolo 9.1)."
                )
            _record(issue, _state_name(issue), text)
            _notify(issue, [member], "atlante_client_reminder", _state_name(issue), text)
            done["reminders"] += 1
    return done
