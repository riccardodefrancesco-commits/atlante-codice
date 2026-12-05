# Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""The invented test data put back as before a trial (trial_reset.py), so the same steps can be tried again."""

import pytest

from plane.atlante import approvals
from plane.atlante.models import ClientApproval
from plane.atlante.tests.conftest import create, executors, logged_in
from plane.atlante.tests.test_approvazioni import answer, approval_url, sent_days_ago, to_client
from plane.atlante.trial_reset import back_to_silent_consent
from plane.db.models import Issue, IssueActivity, Notification


@pytest.mark.unit
@pytest.mark.django_db
def test_the_test_data_go_back_to_the_silent_consent_to_confirm(team, video):
    """Test data (trials of 10 and 11 November): DLVV-6 and ALFV-10 are put back to "Silenzio-assenso da
    confermare" after every trial. What came after the answer of the client goes away; what was before stays."""
    member = logged_in(team.membro)
    issue, _ = create(member, video, name="Reel listino autunno")
    # A script approved before: it is not touched.
    issue = to_client(member, video, issue, "approvazione_script")
    issue, _ = answer(member, video, issue, esito="approvata")
    issue = to_client(member, video, issue, "approvazione_cliente")
    sent_days_ago(issue, 20)
    sent_on = approvals.open_approval(issue).sent_on
    # Nothing was answered yet: nothing to take back.
    assert back_to_silent_consent(issue) is False

    issue, _ = answer(member, video, issue, esito="modifiche", nota="Musica più bassa", conta=True)
    issue = to_client(member, video, issue, "approvazione_cliente")
    issue, _ = answer(member, video, issue, esito="modifiche", nota="Voce più chiara", conta=True)
    assert approvals.used_rounds(issue) == 2 and issue.state_id == video.states["montaggio"].id

    assert back_to_silent_consent(issue, executor=video.davide) is True
    issue = Issue.objects.get(pk=issue.pk)
    assert issue.state_id == video.states["approvazione_cliente"].id
    assert executors(issue) == {video.davide.id}
    assert approvals.used_rounds(issue) == 0
    box = member.get(approval_url(video, issue)).data["approval"]
    assert (box["status"], box["to_confirm"], box["sent_on"]) == ("attesa", True, sent_on.isoformat())
    assert not IssueActivity.objects.filter(issue=issue, comment__startswith="Il cliente ha chiesto").exists()
    assert not Notification.objects.filter(
        entity_identifier=issue.id, data__issue_activity__field="atlante_client_changes"
    ).exists()
    # The script approved before is still there, with its line in the history.
    script = ClientApproval.objects.get(issue=issue, phase="approvazione_script")
    assert script.status == ClientApproval.APPROVED
    assert IssueActivity.objects.filter(issue=issue, comment__startswith="Approvata dal cliente").exists()
    # And the trial can start again: the changes are recorded as the first round.
    issue, data = answer(member, video, issue, esito="modifiche", nota="Musica più bassa", conta=True)
    assert (data["status"], data["used"]) == ("modifiche", 1)

