# Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""#103, scelta di Rick del 26 novembre: la frase di "Assegna" dice da dove viene la data della consegna, e "già
passata" ogni volta che la data è prima di oggi. Prima diceva sempre l'urgenza ("Standard (7 gg): se la assegni
oggi, la consegna è martedì 17") anche per una copertina che prende la consegna del video, già passata.
Scelta di Rick del 26 novembre (prova dei passi 3, 4 e 5): una data che non è di questo mese porta anche il mese
("lunedì 26 ottobre, già passata"); le date di questo mese restano corte ("martedì 17")."""

from datetime import date

import pytest

from plane.atlante.home import assign_menu
from plane.atlante.models import TaskDate
from plane.atlante.tests.conftest import create, logged_in
from plane.db.models import Issue

TUESDAY = date(2026, 11, 24)


def video_and_cover(video):
    issue, _ = create(logged_in(video.davide), video, priority="medium")
    return issue, Issue.issue_objects.get(parent=issue)


def text(issue, video):
    return assign_menu(Issue.issue_objects.get(pk=issue.pk), video.davide, TUESDAY)["due_text"]


@pytest.mark.django_db
def test_the_cover_says_the_delivery_is_the_video_s(team, video):
    issue, cover = video_and_cover(video)
    Issue.issue_objects.filter(pk=issue.pk).update(target_date=date(2026, 12, 1))
    assert text(cover, video) == "La consegna è quella del video: martedì 1 dicembre."


@pytest.mark.django_db
def test_the_cover_says_when_the_delivery_of_the_video_is_already_past(team, video):
    issue, cover = video_and_cover(video)
    Issue.issue_objects.filter(pk=issue.pk).update(target_date=date(2026, 11, 17))
    assert text(cover, video) == "La consegna è quella del video: martedì 17, già passata."


@pytest.mark.django_db
def test_the_cover_of_a_video_without_a_delivery_counts_its_urgency(team, video):
    issue, cover = video_and_cover(video)
    Issue.issue_objects.filter(pk=issue.pk).update(target_date=None)
    # Seven working days from Tuesday 24 November: Thursday 3 December, another month.
    assert text(cover, video) == (
        "Il video non ha ancora una consegna. Standard (7 gg): se la assegni oggi, la consegna è giovedì 3 dicembre."
    )


@pytest.mark.django_db
def test_a_phase_counting_from_a_date_says_which_date(team, video):
    issue, _ = video_and_cover(video)
    TaskDate.objects.update_or_create(issue=issue, kind="riprese", defaults={"day": date(2026, 12, 3)})
    # Script: two working days before the shooting.
    assert text(issue, video) == "La consegna viene dalla data delle riprese: martedì 1 dicembre."
    TaskDate.objects.filter(issue=issue, kind="riprese").update(day=date(2026, 11, 20))
    assert text(issue, video) == "La consegna viene dalla data delle riprese: mercoledì 18, già passata."


@pytest.mark.django_db
def test_a_day_of_another_month_says_the_month(team, video):
    """The test of 26 November: "lunedì 26, già passata" on Thursday 26 November looked like today."""
    issue, cover = video_and_cover(video)
    Issue.issue_objects.filter(pk=issue.pk).update(target_date=date(2026, 10, 26))
    assert text(cover, video) == "La consegna è quella del video: lunedì 26 ottobre, già passata."
    Issue.issue_objects.filter(pk=issue.pk).update(target_date=date(2026, 11, 30))
    assert text(cover, video) == "La consegna è quella del video: lunedì 30."
    Issue.issue_objects.filter(pk=issue.pk).update(target_date=date(2027, 1, 4))
    assert text(cover, video) == "La consegna è quella del video: lunedì 4 gennaio."
