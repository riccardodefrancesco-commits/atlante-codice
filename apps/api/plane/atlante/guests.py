# Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""What a guest of a project does not see of Atlante's data (security reviewer, fine 0.5, point 8): the lines that
Atlante writes in the Storico tell rounds paid, reminders to the client and the names of the internal reviewers.
Today a guest is not a client, but the client portal (0.10) starts from here."""

from plane.db.models import ProjectMember

GUEST = 5


def without_atlante_lines(activities, user):
    """Plane's history rows without Atlante's lines in the projects where `user` is a guest: the one place, used by
    the Storico of a task, the activity of a person in their profile and the public API (second security review of
    the giro di fine 0.5)."""
    return activities.exclude(field__startswith="atlante_", project_id__in=guest_projects(user))


def guest_projects(user):
    return ProjectMember.objects.filter(member=user, is_active=True, role=GUEST).values("project_id")
