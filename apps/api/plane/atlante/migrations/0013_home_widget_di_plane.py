# Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

from django.db import migrations

PLANE_WIDGETS_OFF = ("quick_links", "recents", "my_stickies")


def plane_widgets_off(apps, schema_editor):
    """The Home by role (compito 03, pezzo 2): Plane's quick links, recents and stickies are not in the Home at the
    start. Once, for who had them on; one switches them on again in "Gestisci widget"."""
    WorkspaceHomePreference = apps.get_model("db", "WorkspaceHomePreference")
    WorkspaceHomePreference.objects.filter(key__in=PLANE_WIDGETS_OFF).update(is_enabled=False)


class Migration(migrations.Migration):
    dependencies = [
        ("atlante", "0012_parti_finite"),
        ("db", "0125_reset_project_deploy_board_identity"),
    ]

    operations = [migrations.RunPython(plane_widgets_off, migrations.RunPython.noop)]
