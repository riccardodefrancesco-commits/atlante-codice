# Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Every file of our server code, migrations included, starts with the licence note."""

from pathlib import Path

NOTE = "# SPDX-License-Identifier: AGPL-3.0-only"
ATLANTE = Path(__file__).resolve().parents[1]


def test_every_file_has_the_licence_note():
    missing = [
        str(path.relative_to(ATLANTE))
        for path in sorted(ATLANTE.rglob("*.py"))
        if path.stat().st_size > 0 and NOTE not in path.read_text(encoding="utf-8").splitlines()[:3]
    ]
    assert missing == []
