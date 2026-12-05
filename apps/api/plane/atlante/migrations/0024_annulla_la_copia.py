# Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

""" "Annulla la copia" in the menu of a copy, while nobody has worked on it (Rick, 15 November 2026): when somebody
has, the register of the copies remembers it."""

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("atlante", "0023_duplica"),
    ]

    operations = [
        migrations.AddField(
            model_name="taskcopy",
            name="used_at",
            field=models.DateTimeField(blank=True, null=True),
        ),
    ]
