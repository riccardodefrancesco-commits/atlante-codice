# Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Atlante refuses the publication of a project on the web (plane/atlante/publishing.py; Rick, 16 November 2026).
Plane's own tests of the publication check Plane's code, which stays in the copy, hidden: for those tests only the
refusal is off, so they keep saying whether a security fix of Plane on that code still holds. That Atlante refuses
is checked by plane/atlante/tests/test_pubblica_progetto.py. This file is ours: Plane has none here."""

import pytest


@pytest.fixture(autouse=True)
def _plane_publication_as_plane_wrote_it(request, monkeypatch):
    if request.module.__name__.rsplit(".", 1)[-1].startswith("test_deploy_board"):
        monkeypatch.setattr("plane.atlante.publishing.PUBLISHING_REFUSED", False)
