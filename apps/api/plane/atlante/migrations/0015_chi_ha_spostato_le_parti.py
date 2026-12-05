# Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

from datetime import timedelta

from django.db import migrations

# The history of Plane writes the move a moment after the part is recorded: the same request.
NEAR = timedelta(minutes=2)


def who_moved_the_parts(apps, schema_editor):
    """The parts finished before 1 November did not keep who moved the task on (PartDone.created_by, used for
    "Chiusa da Rick oggi" instead of "Hai finito oggi"). Once, it is taken from the history of Plane: the move of the
    task to the same phase, at the same moment. Where the history has nothing, it stays empty: "Hai finito"."""
    PartDone = apps.get_model("atlante", "PartDone")
    IssueActivity = apps.get_model("db", "IssueActivity")
    for part in PartDone.objects.filter(created_by__isnull=True, to_state__isnull=False):
        actor_id = (
            IssueActivity.objects.filter(
                issue_id=part.issue_id,
                field="state",
                new_identifier=part.to_state_id,
                created_at__gte=part.created_at - NEAR,
                created_at__lte=part.created_at + NEAR,
                actor__isnull=False,
            )
            .order_by("created_at")
            .values_list("actor_id", flat=True)
            .first()
        )
        if actor_id:
            PartDone.objects.filter(pk=part.pk).update(created_by_id=actor_id)


class Migration(migrations.Migration):
    dependencies = [
        ("atlante", "0014_amministratori_in_ogni_progetto"),
        ("db", "0125_reset_project_deploy_board_identity"),
    ]

    operations = [migrations.RunPython(who_moved_the_parts, migrations.RunPython.noop)]
