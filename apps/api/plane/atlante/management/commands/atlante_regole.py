# Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""The automatic rules of Atlante (assaggio C): what they are, which projects they hold for and what they
would do, before they do it (docs/specifica/05-automazioni.md, section 9: "prova prima di accendere").

Usage, inside the api container:
    python manage.py atlante_regole                              # the rules and the projects in their scope
    python manage.py atlante_regole --prova [--giorno 2026-10-30]  # what they would do that morning: nothing changes
"""

from datetime import date

from django.core.management.base import BaseCommand, CommandError

from plane.atlante import rules
from plane.atlante.phases import people_names, today, with_article


class Command(BaseCommand):
    help = "Le regole automatiche di Atlante: dove valgono e cosa farebbero, senza farlo."

    def add_arguments(self, parser):
        parser.add_argument("--prova", action="store_true", help="Cosa farebbero le regole quella mattina.")
        parser.add_argument("--giorno", help="La mattina da provare (AAAA-MM-GG); di solito oggi.")

    def handle(self, *args, **options):
        try:
            day = date.fromisoformat(options["giorno"]) if options["giorno"] else today()
        except ValueError:
            raise CommandError("--giorno vuole una data AAAA-MM-GG.") from None
        for rule in rules.RULES:
            projects = rule.projects().select_related("project", "project__workspace")
            self.stdout.write(f"Regola «{rule.name}» (ricetta {rule.recipe}): {rule.what_text}.")
            self.stdout.write(f"  Quando: {rule.when_text}. Dove: {rule.scope_text}, oggi {projects.count()}.")
            for link in projects.order_by("project__workspace__slug", "project__identifier"):
                self.stdout.write(f"    {link.project.workspace.slug} · {link.project.identifier} {link.project.name}")
        if not options["prova"]:
            return
        actions = rules.planned(day)
        self.stdout.write(f"Prova per la mattina {with_article('del', day)}: {len(actions)} avvisi, nessuno mandato.")
        for action in actions:
            code = f"{action.issue.project.identifier}-{action.issue.sequence_id}"
            self.stdout.write(
                f"  {code} {action.issue.name}: avviso per {people_names(action.receivers)}, «{action.notice}»"
            )
