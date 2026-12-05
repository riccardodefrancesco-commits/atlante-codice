# Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

from django.db import migrations
from django.utils import timezone

MENTIONED = "in_app:issue_activities:mentioned"
# As plane/atlante/notices.py on 1 November 2026: the field of a notice -> its type.
FIELD_KIND = {
    "atlante_phase": "tocca_a_te",
    "atlante_can_fix": "correzioni",
    "atlante_client_changes": "correzioni",
    "atlante_to_review": "da_guardare",
    "atlante_all_seen": "nessuna_correzione",
    "atlante_after_publication": "consegna_spostata",
    "atlante_to_assign": "da_assegnare",
    "atlante_client_reminder": "cliente",
    "atlante_silent_consent": "cliente",
    "atlante_client_late": "cliente",
    "atlante_rule": "promemoria",
}


def notices_with_their_type(apps, schema_editor):
    """The notices already there (compito 03, pezzo 5): the useful ones get their type and client, as the new ones;
    Plane's others (phase, urgency, labels, dates, comments to everybody...) go among the archived ones, so the list
    and the number of the unread ones start clean. Nothing is deleted."""
    Notification = apps.get_model("db", "Notification")
    IssueClient = apps.get_model("atlante", "IssueClient")
    ProjectClient = apps.get_model("atlante", "ProjectClient")
    now = timezone.now()
    for notice in Notification.objects.filter(entity_name="issue").iterator():
        data = dict(notice.data or {})
        if (data.get("atlante") or {}).get("kind"):
            continue
        activity = data.get("issue_activity") or {}
        field = activity.get("field")
        if notice.sender == MENTIONED and field == "comment":
            kind = "menzione"
        elif field == "assignees" and str(activity.get("new_identifier")) == str(notice.receiver_id):
            kind = "tocca_a_te"
        else:
            kind = FIELD_KIND.get(field)
        if kind is None:
            if notice.archived_at is None:
                Notification.objects.filter(pk=notice.pk).update(archived_at=now)
            continue
        client_id = (
            IssueClient.objects.filter(issue_id=notice.entity_identifier).values_list("client_id", flat=True).first()
            or ProjectClient.objects.filter(project_id=notice.project_id, project__deleted_at__isnull=True)
            .values_list("client_id", flat=True)
            .first()
        )
        data["atlante"] = {"kind": kind, "client_id": str(client_id) if client_id else None}
        Notification.objects.filter(pk=notice.pk).update(data=data)


class Migration(migrations.Migration):
    dependencies = [
        ("atlante", "0015_chi_ha_spostato_le_parti"),
        ("db", "0125_reset_project_deploy_board_identity"),
    ]

    operations = [migrations.RunPython(notices_with_their_type, migrations.RunPython.noop)]
