# Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Invented test data put back as before a trial, so that the same steps can be tried again (never real data: the
only caller is the command atlante_dati_prova, which refuses to run outside the test environment)."""

from django.db import transaction

from plane.atlante.models import ClientApproval, Correction, InternalReview, PartDone, PhaseEntry
from plane.db.models import Issue, IssueActivity, IssueAssignee, Notification


def back_to_silent_consent(issue, executor=None, phase="approvazione_cliente"):
    """The task is again where it was before somebody recorded the client's first answer in `phase`: in that phase,
    sent on the same day as then, with no answer. If the 15 days have gone it shows "Silenzio-assenso da confermare"
    (trials of 10 and 11 November: DLVV-6 and ALFV-10 had to be put back by hand each time).

    What the trial wrote from that moment on goes away: the requests of the client and their corrections, the
    internal reviews, the parts done, the lines of the history and the notices. What the automatic rules already said
    stays said (RuleRun), so no reminder is sent twice. Returns False, and changes nothing, when the task was never
    sent to the client or has no answer to take back."""
    sent = ClientApproval.objects.filter(issue=issue, phase=phase, sent_on__isnull=False)
    first = sent.order_by("created_at").first()
    if first is None or first.state_id is None or first.decided_at is None:
        return False
    since = first.decided_at
    with transaction.atomic():
        # Only what came after that answer: the approvals of the phases before (a script already approved) stay.
        ClientApproval.objects.filter(issue=issue, created_at__gte=since).exclude(pk=first.pk).delete()
        Correction.objects.filter(issue=issue, created_at__gte=since).delete()
        InternalReview.objects.filter(issue=issue, created_at__gte=since).delete()
        PartDone.objects.filter(issue=issue, created_at__gte=since).delete()
        PhaseEntry.objects.filter(issue=issue, created_at__gte=since).delete()
        IssueActivity.objects.filter(issue=issue, created_at__gte=since).delete()
        Notification.objects.filter(entity_identifier=issue.id, entity_name="issue", created_at__gte=since).delete()
        first.status = ClientApproval.WAITING
        first.decided_at = None
        first.decided_by = None
        first.next_state = None
        first.note = ""
        first.counts_round = True
        first.save()
        # Without the signals: no rule of the phase runs and nobody is told.
        Issue.all_objects.filter(pk=issue.pk).update(state_id=first.state_id, completed_at=None)
        if executor is not None:
            IssueAssignee.objects.filter(issue=issue).exclude(assignee=executor).delete()
            IssueAssignee.objects.get_or_create(
                issue=issue,
                assignee=executor,
                defaults={"project_id": issue.project_id, "workspace_id": issue.workspace_id},
            )
    return True
