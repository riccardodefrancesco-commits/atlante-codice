# Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Release 0.4: the delivery times start when the client has sent all the materials (Condizioni Generali
3.0, article 5.4; docs/specifica/08-fasi-dei-contenuti.md, section 9; design system, table 15, "Materiali
mancanti").

- Someone in the team writes what is missing ("i testi e le foto del prodotto"): the task waits, its
  delivery date is taken away and the days do not run.
- "Segna come arrivati": the days start from that day, with the urgency of the task (or the working
  days of its phase), as if it had been assigned then.
- Only the rules that count from the assignment wait (urgency, working days). A date of the task
  (shooting, publication) and the client's 15 days do not move.
"""

from django.db import transaction

from plane.atlante.models import ClientMaterials
from plane.atlante.phases import (
    WAITING,
    _assignment,
    _covers_follow,
    _current_executors,
    _deadline,
    _record,
    _set_deadline,
    _state_name,
    deadline_rule,
    italian_date,
    person_name,
    today,
    with_article,
)

WAITING_SENTENCE = (
    "I giorni di consegna partono quando arrivano tutti i materiali, come dice l'articolo 5.4 delle Condizioni "
    "Generali."
)


def open_request(issue):
    """What the client still has to send for the task, or None."""
    return ClientMaterials.objects.filter(issue=issue, arrived_on__isnull=True).first()


def counts_from_arrival(issue):
    """The rule of the task's phase counts from the assignment: it waits for the materials too."""
    rule = deadline_rule(issue)
    return rule is not None and rule[0] in WAITING


def ask(issue, missing, user, requested_on=None):
    """The task waits for the client's materials: its delivery date goes away until they arrive."""
    with transaction.atomic():
        request = ClientMaterials.objects.create(
            issue=issue, missing=missing.strip(), requested_on=requested_on or today(), requested_by=user
        )
        stops = counts_from_arrival(issue)
        if stops and issue.target_date is not None:
            _set_deadline(issue, None)
        text = (
            f"In attesa dei materiali del cliente: mancano {request.missing}. Richiesti "
            f"{with_article('il', request.requested_on)}, segnato da {person_name(user)}."
        )
        if stops:
            text += f" {WAITING_SENTENCE}"
        _record(issue, _state_name(issue), text, actor=user)
    return request


def arrived(issue, request, user):
    """All the materials arrived: the days start today, as from an assignment."""
    day = today()
    with transaction.atomic():
        request.arrived_on = day
        request.arrived_by = user
        request.save(update_fields=["arrived_on", "arrived_by", "updated_at"])
        parts = [f"Materiali del cliente arrivati, segnato da {person_name(user)}."]
        if counts_from_arrival(issue):
            if _current_executors(issue):
                assignment = _assignment(issue)
                assignment.assigned_on = day
                assignment.save(update_fields=["assigned_on", "updated_at"])
                due, why = _deadline(issue, deadline_rule(issue), day)
                if due is not None:
                    _set_deadline(issue, due)
                    parts.append(
                        f"Consegna: {italian_date(due)} ({why.replace('assegnazione', 'arrivo dei materiali')})."
                    )
            else:
                parts.append("La consegna si calcola quando qualcuno viene assegnato.")
        _record(issue, _state_name(issue), " ".join(parts), actor=user)
        _covers_follow(issue)
    return request


def materials_payload(issue):
    """For the box under the title (design system, table 15)."""
    request = open_request(issue)
    if request is None:
        return {"materials": None}
    return {
        "materials": {
            "missing": request.missing,
            "requested_on": request.requested_on.isoformat(),
            "requested_by": person_name(request.requested_by) if request.requested_by else None,
            "stops_deadline": counts_from_arrival(issue),
        }
    }
