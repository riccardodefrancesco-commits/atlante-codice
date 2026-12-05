# Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Release 0.4: the Revisioni section of a task (screen 10, approved by Rick on 26 October; requests 7 and 9;
docs/specifica/13-design-system.md, "Decisioni del 26 ottobre").

- Every round has two moments: the internal review of the team and the client's answer. They are read from
  the top, the open one first.
- Internal review: when the task enters "Revisione interna" a review opens. Its reviewers are the "Revisori"
  of the task (otherwise the responsible person): they get a notice and each one marks "Visto"; who corrects
  is told "Puoi correggere" only when all of them have looked (request 9). Who corrects is the executor of
  the phase: the people of the phase the work came from (the editor for a video, the graphic designer for a
  post). The corrections are made without leaving the phase; "Passa a <fase dopo>" lights up when all have
  looked and every correction has its tick (Rick, 28 October: the designs of release 0.5).
- Every correction is a row with a tick inside the task, never a task of its own. Next to it an optional
  reference that depends on the kind of work: the minute of a video, the slide, the page, the element of the
  brand; for posts and graphics an image with the marks, attached to the task.
- The client's changes arrive here from "Chiedi modifiche" (table 15), until the portal (0.10). Who records
  them proposes a full revision round or a micro fix; who makes the change decides, with "Cambia".
- The rounds: the first version sent to the client is not a round (file _1); every full revision round asked by
  the client is one: the first request starts round 1 (file _2), the second round 2 (file _3). The rounds included
  are those of the client's contract, the others are paid: with 2 included the third request is the first paid
  (Rick, 10 November). A micro fix (file _1.1, _1.2) does not count. The same number everywhere: sheet, card,
  history, notices, Home.
"""

import uuid

from django.db import transaction
from django.utils import timezone

from plane.atlante.approvals import included_rounds, used_rounds
from plane.atlante.models import ClientApproval, Correction, InternalReview, ReviewSeen
from plane.atlante.phases import (
    ROME,
    _current_executors,
    _notify,
    _record,
    _state_name,
    people_in_role,
    people_names,
    person_name,
    phase_of,
    record_by_person,
    responsible,
    team_members,
    today,
    work_type,
)
from plane.atlante.phases import fixers as _fixers
from plane.atlante.project_templates import REVIEWER_ROLE
from plane.db.models import FileAsset, User

REVIEW_PHASE = "revisione_interna"

# The reference of a correction, by kind of work (screen 10, "Il riferimento cambia con il tipo di lavoro").
# "immagine": no field, the image with the marks is attached. Report, onboarding and the rest: only the text.
REFERENCES = {
    "video": "minuto",
    "youtube": "minuto",
    "carosello": "slide",
    "stories": "slide",
    "sito": "pagina",
    "brand": "elemento",
    "post": "immagine",
    "copertina": "immagine",
    "grafica": "immagine",
    "adv": "immagine",
}
TEXT_LIMIT, REFERENCE_LIMIT = 1000, 60


class ReviewError(Exception):
    """What the person asked cannot be done: the message says why, in Italian."""


def corrections_word(count):
    return "1 correzione" if count == 1 else f"{count} correzioni"


# Internal review


def open_review(issue):
    return InternalReview.objects.filter(issue=issue, closed_at__isnull=True).first()


def task_reviewers(issue):
    """The "Revisori" of the task (chosen on it, otherwise the project's), in order of name; without them the
    responsible person (design system, table 14)."""
    ids = team_members(issue.project_id, people_in_role(issue, REVIEWER_ROLE)[0])
    if not ids:
        member, _ = responsible(issue)
        ids = [member] if member else []
    ordered = User.objects.filter(id__in=ids).order_by("first_name", "display_name")
    return [str(member_id) for member_id in ordered.values_list("id", flat=True)]


def reviewers(review):
    """Who has to look: the reviewers of the task while the review is open (they can change), afterwards
    the people kept when it closed."""
    if review.closed_at is None:
        return task_reviewers(review.issue)
    return list(review.reviewer_ids)


def fixers(issue, phase_key):
    """Who corrects the work of a phase: member ids as strings."""
    return [str(member_id) for member_id in _fixers(issue, phase_key)[0]]


def review_fixers(issue, review):
    """Who corrects in the open review: the executors of the task, changed by hand or not."""
    current = [str(member_id) for member_id in _current_executors(issue)]
    return current or fixers(issue, review.back_phase)


def phase_entered(issue, phase, previous):
    """Called for every new phase of a task, before the executors change: a review open in another phase
    closes, with the reviewers it had; entering "Revisione interna" opens a new one. `previous` is the key
    of the phase the task comes from."""
    for review in InternalReview.objects.filter(issue=issue, closed_at__isnull=True).exclude(state_id=issue.state_id):
        review.reviewer_ids = reviewers(review)
        review.closed_at = timezone.now()
        review.save(update_fields=["reviewer_ids", "closed_at", "updated_at"])
    if phase is None or phase.key != REVIEW_PHASE or open_review(issue) is not None:
        return None
    review = InternalReview.objects.create(
        issue=issue, state_id=issue.state_id, back_phase=previous or "", opened_on=today()
    )
    who = reviewers(review)
    if who:
        text = "Da guardare: il lavoro è in Revisione interna. Guardalo e segna «Visto» nella sezione Revisioni."
        _record(issue, _state_name(issue), f"Revisori: {people_names(who)}.")
        _notify(issue, who, "atlante_to_review", _state_name(issue), text)
    return review


def rounds_before(issue, moment):
    """The full revision rounds the client asked before a moment: the round in progress then (0: the first
    version). The file of that moment is _<rounds + 1>."""
    return ClientApproval.objects.filter(
        issue=issue, status=ClientApproval.CHANGES, counts_round=True, decided_at__lt=moment
    ).count()


def extra_number(number, included):
    """Which paid round this is: with 2 rounds in the contract the third request is 1, the fourth is 2. 0 while the
    rounds of the contract last (Rick, 11 November: the paid rounds are numbered, to tell them apart)."""
    return max(number - included, 0) if included is not None else 0


def round_name(number, included=None):
    """ "prima versione", "giro 1", "giro 2"; past the rounds of the contract "giro extra 1", "giro extra 2", the
    name the card, the history and the Home use (Rick, 10 November: the same name of the round everywhere)."""
    if number == 0:
        return "prima versione"
    extra = extra_number(number, included)
    return f"giro extra {extra}" if extra else f"giro {number}"


def mark_seen(issue, review, user):
    """A reviewer has looked at the work. When all of them have, who corrects is told."""
    if review is None or review.closed_at is not None:
        raise ReviewError("Questa task non è in revisione interna.")
    if str(user.id) not in reviewers(review):
        raise ReviewError("Segna visto solo chi rivede la task: i revisori della task.")
    if ReviewSeen.objects.filter(review=review, reviewer=user).exists():
        raise ReviewError("Hai già segnato visto.")
    with transaction.atomic():
        ReviewSeen.objects.create(review=review, reviewer=user)
        record_by_person(
            issue,
            user,
            "ha segnato visto: ha guardato il lavoro "
            f"(revisione interna, {round_name(rounds_before(issue, review.created_at), included_rounds(issue))}).",
        )
        check_all_seen(issue, review)


def check_all_seen(issue, review):
    """Once, when every reviewer has looked: with corrections who corrects gets "Puoi correggere", without
    who corrects hears "Nessuna correzione": the task can go on (table "Chi riceve cosa", 28 October)."""
    if review is None or review.closed_at is not None or review.all_seen_at is not None:
        return False
    required = reviewers(review)
    seen = {str(member_id) for member_id in review.seen.values_list("reviewer_id", flat=True)}
    if not required or not set(required) <= seen:
        return False
    review.all_seen_at = timezone.now()
    review.save(update_fields=["all_seen_at", "updated_at"])
    names = people_names(required)
    count = review.corrections.count()
    state_name = _state_name(issue)
    who = review_fixers(issue, review)
    if count:
        verb = "può" if len(who) == 1 else "possono"
        text = (
            f"Hanno guardato tutti ({names}): {people_names(who) or 'chi corregge'} {verb} correggere. "
            f"Le correzioni sono {count}."
        )
        _record(issue, state_name, text)
        _notify(issue, who, "atlante_can_fix", corrections_word(count), text)
    else:
        text = f"Hanno guardato tutti ({names}), senza correzioni: la task può andare avanti."
        _record(issue, state_name, text)
        _notify(issue, who, "atlante_all_seen", state_name, text)
    return True


def executors_changed(issue):
    """The reviewers of an open review changed: maybe the ones left have all looked."""
    check_all_seen(issue, open_review(issue))


# Corrections


def current_block(issue):
    """Where a new correction goes: the open internal review, otherwise the client's changes being made
    (the task is in the phase they sent it back to). None when no round is in progress."""
    review = open_review(issue)
    if review is not None:
        return review
    last = latest_changes(issue)
    if last is not None and last.next_state_id == issue.state_id:
        return last
    return None


def latest_changes(issue):
    return ClientApproval.objects.filter(issue=issue, status=ClientApproval.CHANGES).order_by("-decided_at").first()


def clean_correction(issue, text, reference="", attachment=None):
    """(text, reference, attachment asset) checked, or ReviewError."""
    text = str(text or "").strip()
    reference = str(reference or "").strip()
    if not text:
        raise ReviewError("Scrivi la correzione.")
    if len(text) > TEXT_LIMIT:
        raise ReviewError(f"Una correzione sta in {TEXT_LIMIT} caratteri.")
    if len(reference) > REFERENCE_LIMIT:
        raise ReviewError(f"Il riferimento sta in {REFERENCE_LIMIT} caratteri.")
    asset = None
    if attachment:
        try:
            uuid.UUID(str(attachment))
        except ValueError:
            raise ReviewError("L'immagine va allegata a questa task.") from None
        asset = FileAsset.objects.filter(
            pk=attachment,
            issue_id=issue.id,
            entity_type=FileAsset.EntityTypeContext.ISSUE_ATTACHMENT,
            is_uploaded=True,
        ).first()
        if asset is None:
            raise ReviewError("L'immagine va allegata a questa task.")
    return text, reference, asset


def add_correction(issue, user, text, reference="", attachment=None, block=None):
    """A row with a tick, in the round in progress (or in `block`, an internal review or a client answer)."""
    block = block if block is not None else current_block(issue)
    if block is None:
        raise ReviewError(
            "Non c'è un giro in corso: le correzioni si scrivono durante la revisione interna "
            "o quando il cliente chiede modifiche."
        )
    text, reference, asset = clean_correction(issue, text, reference, attachment)
    source = {"review": block} if isinstance(block, InternalReview) else {"approval": block}
    correction = Correction(issue=issue, text=text, reference=reference, attachment=asset, **source)
    correction.created_by = user
    correction.save()
    return correction


def set_done(issue, correction_id, user, done):
    correction = Correction.objects.filter(issue=issue, pk=correction_id).first()
    if correction is None:
        raise ReviewError("Correzione non trovata.")
    if done and correction.done_at is None:
        correction.done_at, correction.done_by = timezone.now(), user
    elif not done:
        correction.done_at, correction.done_by = None, None
    correction.save(update_fields=["done_at", "done_by", "updated_at"])
    return correction


# Revision round or micro fix


def change_type(issue, user, counts):
    """ "Cambia": who makes the change decides if the client's last changes are a full revision round
    (file _2) or a micro fix (file _1.1). The rounds of what was sent after follow."""
    approval = latest_changes(issue)
    if approval is None:
        raise ReviewError("Il cliente non ha chiesto modifiche su questa task.")
    who = fixers_of_changes(issue, approval)
    if str(user.id) not in who:
        raise ReviewError(f"Lo decide chi fa la modifica: {people_names(who) or 'nessuno, per ora'}.")
    if approval.counts_round == counts:
        raise ReviewError("È già così.")
    with transaction.atomic():
        approval.counts_round = counts
        approval.save(update_fields=["counts_round", "updated_at"])
        for later in ClientApproval.objects.filter(issue=issue, created_at__gt=approval.decided_at):
            later.round = rounds_before(issue, later.created_at) + 1
            later.save(update_fields=["round", "updated_at"])
        record_by_person(
            issue,
            user,
            f"ha cambiato il tipo delle modifiche del cliente: {change_label(issue, approval)}.",
        )
    return approval


def fixers_of_changes(issue, approval):
    _, phase = phase_of(approval.next_state_id) if approval.next_state_id else (None, None)
    return fixers(issue, phase.key if phase else "")


def change_label(issue, approval):
    """What the client's changes started: "giro di revisione, file _2", "giro extra 1, a pagamento" or "micro
    correzione, non conta"."""
    if not approval.counts_round:
        return "micro correzione, non conta"
    number = rounds_before(issue, approval.decided_at) + 1  # this request among the ones that count
    extra = extra_number(number, included_rounds(issue))
    if extra:
        return f"giro extra {extra}, a pagamento"
    return f"giro di revisione, file _{number + 1}"


# The section


def _person(user_id, names):
    key = str(user_id) if user_id else None
    return {"id": key, "name": names.get(key, "")} if key else None


def _correction_row(correction, names):
    asset = correction.attachment
    return {
        "id": str(correction.id),
        "text": correction.text,
        "reference": correction.reference,
        "attachment": (
            {
                "id": str(asset.id),
                "name": (asset.attributes or {}).get("name") or "immagine",
                "url": asset.asset_url,
            }
            if asset is not None and asset.deleted_at is None
            else None
        ),
        "author": _person(correction.created_by_id, names),
        "created_at": correction.created_at.isoformat(),
        "done_at": correction.done_at.isoformat() if correction.done_at else None,
        "done_by": _person(correction.done_by_id, names),
    }


def reviews_payload(issue, user):
    """Everything the section shows, newest first; None blocks when the task has had no review yet."""
    reviews = list(InternalReview.objects.filter(issue=issue).prefetch_related("seen"))
    changes = list(
        ClientApproval.objects.filter(issue=issue, status=ClientApproval.CHANGES).select_related("decided_by")
    )
    corrections = list(Correction.objects.filter(issue=issue).select_related("attachment", "attachment__workspace"))
    people = set()
    for correction in corrections:
        people.update({correction.created_by_id, correction.done_by_id})
    for review in reviews:
        people.update(reviewers(review))
        people.update(seen.reviewer_id for seen in review.seen.all())
    current = current_block(issue)
    open_one = open_review(issue)
    open_fixers = review_fixers(issue, open_one) if open_one else []
    last_changes = latest_changes(issue)
    changes_fixers = fixers_of_changes(issue, last_changes) if last_changes else []
    people.update(open_fixers + changes_fixers)
    names = {str(person.id): person_name(person) for person in User.objects.filter(id__in=[p for p in people if p])}

    def rows(**source):
        return [_correction_row(c, names) for c in corrections if all(getattr(c, k) == v for k, v in source.items())]

    blocks = []
    included = included_rounds(issue)
    for review in reviews:
        required = reviewers(review)
        review_round = rounds_before(issue, review.created_at)
        seen_at = {str(seen.reviewer_id): seen.created_at for seen in review.seen.all()}
        own = rows(review_id=review.id)
        blocks.append(
            {
                "kind": "interna",
                "id": str(review.id),
                # The round in progress when the review opened: 0 is the first version.
                "round": review_round,
                "extra": review_round > included,
                "extra_number": extra_number(review_round, included),
                "date": review.opened_on.isoformat(),
                "moment": review.created_at.isoformat(),
                "open": review.closed_at is None,
                "current": isinstance(current, InternalReview) and current.pk == review.pk,
                "reviewers": [
                    {
                        "id": member_id,
                        "name": names.get(member_id, ""),
                        "seen_at": seen_at[member_id].isoformat() if member_id in seen_at else None,
                        "corrections": sum(1 for row in own if row["author"] and row["author"]["id"] == member_id),
                    }
                    for member_id in required
                ],
                "seen": sum(1 for member_id in required if member_id in seen_at),
                "all_seen_at": review.all_seen_at.isoformat() if review.all_seen_at else None,
                "fixers": [_person(m, names) for m in open_fixers] if open_one and open_one.pk == review.pk else [],
                "corrections": own,
            }
        )
    for approval in changes:
        blocks.append(
            {
                "kind": "cliente",
                "id": str(approval.id),
                "round": approval.round,
                "date": timezone.localtime(approval.decided_at, ROME).date().isoformat()
                if approval.decided_at
                else None,
                "moment": approval.decided_at.isoformat() if approval.decided_at else approval.created_at.isoformat(),
                "recorded_by": person_name(approval.decided_by) if approval.decided_by else None,
                "note": approval.note,
                "counts": approval.counts_round,
                "change": change_label(issue, approval),
                "new_round": rounds_before(issue, approval.decided_at) + 2 if approval.decided_at else approval.round + 1,
                "extra": approval.counts_round and rounds_before(issue, approval.decided_at) + 1 > included,
                "extra_number": extra_number(rounds_before(issue, approval.decided_at) + 1, included)
                if approval.counts_round
                else 0,
                "current": isinstance(current, ClientApproval) and current.pk == approval.pk,
                "latest": last_changes is not None and last_changes.pk == approval.pk,
                "corrections": rows(approval_id=approval.id),
            }
        )
    blocks.sort(key=lambda block: block["moment"], reverse=True)
    if not blocks:
        return {"reviews": None}
    used = used_rounds(issue)
    user_id = str(user.id)
    return {
        "reviews": {
            "work_type": work_type(issue),
            "reference": REFERENCES.get(work_type(issue)),
            # The rounds the client asked so far (0: still the first version) and the ones of the contract.
            "round": used,
            "included": included,
            "extra": used > included,
            "extra_number": extra_number(used, included),
            "blocks": blocks,
            "me": {
                "id": user_id,
                "can_mark_seen": bool(
                    open_one
                    and user_id in reviewers(open_one)
                    and not any(str(seen.reviewer_id) == user_id for seen in open_one.seen.all())
                ),
                "can_change_type": bool(last_changes and user_id in changes_fixers),
            },
            "changes_fixers": [_person(member_id, names) for member_id in changes_fixers],
        }
    }
