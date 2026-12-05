# Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

from django.db import migrations

# The sentences that wrote the name of the person, which the history already writes in front of every line.
WITH_NAME = ("ha passato la task alla fase ", "ha cambiato il tipo delle modifiche del cliente: ")
SEEN = "ha guardato il lavoro "
# "Data di pubblicazione: 5 novembre 2026." -> "Pubblicazione: 5 novembre 2026." (glossary).
DATES = {"Data di pubblicazione: ": "Pubblicazione: ", "Data delle riprese: ": "Riprese: "}


def _name(user):
    full = f"{user.first_name} {user.last_name}".strip()
    return full or user.display_name or user.email


def history_without_the_name_twice(apps, schema_editor):
    """The lines already written (Rick's test of the pezzo 5, 3 November): "Virginia Prova Virginia Prova ha passato
    la task..." becomes "Virginia Prova ha passato la task...". Only the lines of Atlante; the text, nothing else."""
    IssueActivity = apps.get_model("db", "IssueActivity")
    for line in IssueActivity.objects.filter(field="atlante_task").select_related("actor").iterator():
        text = line.comment or ""
        name = _name(line.actor) if line.actor else ""
        new = text
        for sentence in WITH_NAME:
            if name and text.startswith(f"{name} {sentence}"):
                new = text[len(name) + 1 :]
        if name and text.startswith(f"Visto: {name} {SEEN}"):
            new = "ha segnato visto: " + text[len(f"Visto: {name} ") :]
        for old, glossary in DATES.items():
            if new.startswith(old):
                new = glossary + new[len(old) :]
        if new != text:
            IssueActivity.objects.filter(pk=line.pk).update(comment=new)


class Migration(migrations.Migration):
    dependencies = [("atlante", "0016_notifiche_con_tipo")]

    operations = [migrations.RunPython(history_without_the_name_twice, migrations.RunPython.noop)]
