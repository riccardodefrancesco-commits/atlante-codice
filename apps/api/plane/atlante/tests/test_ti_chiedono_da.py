# Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""#102: "Ti chiedono" takes the notices from the start of the working day before. The panel says "da ieri" only
when that day is yesterday; otherwise its name ("da venerdì"), as "Domani" becomes "Lunedì"."""

from datetime import date

import pytest

from plane.atlante import example_day
from plane.atlante.home import home_payload, since_word
from plane.atlante.phases import as_on


@pytest.mark.unit
def test_on_a_working_day_after_a_working_day_it_is_yesterday():
    assert since_word(date(2026, 10, 27)) == "ieri"


@pytest.mark.unit
def test_on_sunday_and_monday_it_is_friday():
    # On Saturday the working day before is Friday, which is yesterday.
    assert since_word(date(2026, 11, 21)) == "ieri"
    assert since_word(date(2026, 11, 22)) == "venerdì"
    assert since_word(date(2026, 11, 23)) == "venerdì"


@pytest.mark.unit
def test_the_day_after_a_holiday_is_the_day_before_the_holiday():
    # Tuesday 8 December is a holiday: on Wednesday 9 the panel counts from Monday 7.
    assert since_word(date(2026, 12, 9)) == "lunedì"


@pytest.mark.unit
@pytest.mark.django_db
def test_the_panel_says_from_which_day(team):
    sunday = date(2026, 11, 22)
    people = example_day.build(team.ws, sunday)
    with as_on(sunday):
        panel = home_payload(team.ws, people["virginia"], sunday)["ti_chiedono"]
    assert panel["since"] == "venerdì"
