# Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Richieste in arrivo (Plane's Intake): every project that has them switched on needs its box, Plane's default
Intake. Plane creates it only from the switch in the project settings (the projects of the interface pass
there, zeta3-progetti#15); the projects prepared by our commands get it here (zeta3-progetti#59)."""

from plane.db.models import Intake


def intake_name(project_name):
    """The same name Plane gives to the box from the settings: never shown in the interface."""
    return f"{project_name} Intake"


def ensure_intake_box(project):
    """The box of Richieste in arrivo of a project that has them switched on, created if it is missing."""
    if not project.intake_view:
        return None
    box = Intake.objects.filter(project=project).first()
    return box or Intake.objects.create(name=intake_name(project.name), project=project, is_default=True)
