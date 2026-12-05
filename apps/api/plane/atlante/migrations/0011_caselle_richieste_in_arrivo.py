# Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

from django.db import migrations


def give_the_boxes(apps, schema_editor):
    """zeta3-progetti#59: the projects with Richieste in arrivo switched on but without their box (Plane's
    default Intake) get it, with the name Plane gives it from the settings. The projects of the invented data
    were prepared without it, on the Mac and on the server of the trial: there the list did not open and a
    new request gave an error. Projects that already have a box, or have Richieste in arrivo off, stay as
    they are."""
    Project = apps.get_model("db", "Project")
    Intake = apps.get_model("db", "Intake")
    with_box = set(Intake.objects.filter(deleted_at__isnull=True).values_list("project_id", flat=True))
    lacking = Project.objects.filter(intake_view=True, deleted_at__isnull=True).exclude(id__in=with_box)
    Intake.objects.bulk_create(
        [
            Intake(name=f"{name} Intake", project_id=project_id, workspace_id=workspace_id, is_default=True)
            for project_id, name, workspace_id in lacking.values_list("id", "name", "workspace_id")
        ]
    )


class Migration(migrations.Migration):
    dependencies = [
        ("atlante", "0010_scheda_della_task"),
        ("db", "0125_reset_project_deploy_board_identity"),
    ]

    operations = [migrations.RunPython(give_the_boxes, migrations.RunPython.noop)]
