# Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Rules reviewer, end of release 0.5 (23 November 2026), part C: the rules of the copy of Plane that can be read from
the server code (CLAUDE.md of atlante, "Regole della copia" and "Sicurezza e privacy"; docs/regole/coerenza.md:8).

- Never new columns in Plane's tables: our models have their own tables, and our migrations change only our models.
- Our code in folders called atlante: no migration of ours among Plane's.
- Every file of our server code starts with our licence note (the existing test looks only at the SPDX line).
- Every mark in Plane's server files has the colon and a reason (point 12 of 9 November: 138 bare marks then).
- "Plane" never visible: also in the subjects of the emails that are not in plane/bgtasks (marchio.py looks only
  there)."""

import re
from pathlib import Path

import pytest
from django.apps import apps
from django.db import migrations
from django.db.migrations.loader import MigrationLoader

ATLANTE = Path(__file__).resolve().parents[1]
PLANE = ATLANTE.parent  # /code/plane: the server of Plane, with our app inside
NOTE = "# Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane."
SCHEMA_OPERATIONS = (
    migrations.AddField,
    migrations.AlterField,
    migrations.RemoveField,
    migrations.RenameField,
    migrations.AddIndex,
    migrations.RemoveIndex,
    migrations.AddConstraint,
    migrations.RemoveConstraint,
    migrations.AlterUniqueTogether,
    migrations.AlterIndexTogether,
)


def _plane_python_files():
    return [path for path in sorted(PLANE.rglob("*.py")) if ATLANTE not in path.parents]


@pytest.mark.unit
def test_our_models_have_only_their_own_tables():
    tables = {model.__name__: model._meta.db_table for model in apps.get_app_config("atlante").get_models()}
    assert tables, "the app atlante has no model"
    assert {name: table for name, table in tables.items() if not table.startswith("atlante_")} == {}


@pytest.mark.unit
@pytest.mark.django_db
def test_our_migrations_change_only_our_models():
    """An AddField on a model of Plane would be a new column in a table of Plane."""
    ours = {model._meta.model_name for model in apps.get_app_config("atlante").get_models()}
    loader = MigrationLoader(None, ignore_no_migrations=True)
    wrong = []
    for (app_label, name), migration in sorted(loader.disk_migrations.items()):
        if app_label != "atlante":
            continue
        for operation in migration.operations:
            if isinstance(operation, migrations.RunSQL):
                wrong.append(f"{name}: RunSQL")
            if isinstance(operation, SCHEMA_OPERATIONS):
                model = getattr(operation, "model_name", None) or getattr(operation, "name", "")
                if model.lower() not in ours:
                    wrong.append(f"{name}: {type(operation).__name__} on {model}")
    assert wrong == []


@pytest.mark.unit
def test_no_migration_of_ours_among_plane_s():
    found = [
        str(path.relative_to(PLANE))
        for path in _plane_python_files()
        if "/migrations/" in str(path) and re.search(r"Zeta3|ATLANTE", path.read_text(encoding="utf-8"))
    ]
    assert found == []


@pytest.mark.unit
def test_every_file_of_our_server_starts_with_our_note():
    missing = [
        str(path.relative_to(ATLANTE))
        for path in sorted(ATLANTE.rglob("*.py"))
        if path.stat().st_size > 0 and path.read_text(encoding="utf-8").splitlines()[0] != NOTE
    ]
    assert missing == []


@pytest.mark.unit
def test_every_mark_in_plane_s_server_files_has_a_reason():
    """CLAUDE.md of atlante: "un commento ATLANTE: con il motivo". Names like ATLANTE_SHOW_... are not marks."""
    bare = re.compile(r"#\s*ATLANTE(?![:_A-Z])|#\s*ATLANTE:\s*$")
    found = [
        f"{path.relative_to(PLANE)}:{number}"
        for path in _plane_python_files()
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1)
        if bare.search(line)
    ]
    assert found == []


@pytest.mark.unit
def test_no_email_subject_says_plane():
    subject = re.compile(r"""\bsubject\s*=\s*f?["'][^"']*\bPlane\b(?![./-])""")
    found = [
        f"{path.relative_to(PLANE)}:{number}"
        for path in _plane_python_files()
        if "/tests/" not in str(path)
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1)
        if subject.search(line)
    ]
    assert found == []
