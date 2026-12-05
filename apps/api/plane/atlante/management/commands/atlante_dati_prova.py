# Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Creates invented test data for Atlante: never real data.

Usage, inside the api container:
    python manage.py atlante_dati_prova [--lavori-extra 2000]
    python manage.py atlante_dati_prova --progetto-video   # only the Video project, on existing data
    python manage.py atlante_dati_prova --giornata-05      # the example day of the Home (compito 03, pezzo 2)
    python manage.py atlante_dati_prova --elenco-progetti  # logos and a Brand project for the list (pezzo 6)
    python manage.py atlante_dati_prova --calendario-05    # Elena's month for the calendars (pezzo 3)
    python manage.py atlante_dati_prova --codici-clienti   # the codes of the clients with four letters
    python manage.py atlante_dati_prova --torna-rimandate  # the notices put off come back now, for a test
    python manage.py atlante_dati_prova --silenzio-assenso # DLVV-6 and ALFV-10 back to the silent consent to confirm

It refuses to run unless ATLANTE_AMBIENTE=prova and ATLANTE_PASSWORD_PROVA
(the shared password of the invented users) are set in apps/api/.env.
"""

import os
import random
import uuid
from datetime import timedelta

from crum import impersonate
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from plane.db.models import (
    Issue,
    IssueAssignee,
    IssueLabel,
    Label,
    Notification,
    Profile,
    Project,
    ProjectIdentifier,
    ProjectMember,
    State,
    User,
    Workspace,
    WorkspaceMember,
)
from plane.atlante import example_day, example_projects
from plane.atlante.intake_box import ensure_intake_box
from plane.atlante.models import Client, IssueClient, PhaseBinding, ProjectClient, ProjectRole, TaskDate
from plane.atlante.phases import apply_template, enter_phase, today as rome_today
from plane.atlante.sfera_views import give_missing_work_types, make_produzione_video
from plane.atlante.trial_reset import back_to_silent_consent
from plane.db.models.state import DEFAULT_STATES
from plane.license.models import Instance, InstanceAdmin, InstanceConfiguration

WORKSPACE_SLUG = "zeta3-prova"
WORKSPACE_NAME = "Zeta3 Prova"
EMAIL_DOMAIN = "esempio.it"

ADMIN, MEMBER, GUEST = 20, 15, 5
# Rick, 10 November: the old projects of the test data have an Account (Anna, a member of all of them), so that
# "Progetti senza Account" in the Home shows only real cases. One is left without, to try the box.
ACCOUNT_OF_OLD_PROJECTS = "anna"
# The tasks the trials use for "Silenzio-assenso da confermare": (project code, number, who executes them). After a
# trial has recorded the answer of the client, --silenzio-assenso puts them back (Rick, 11 November).
SILENT_CONSENT_TASKS = (("DLVV", 6, "alessandra"), ("ALFV", 10, "anna"))
PROJECT_LEFT_WITHOUT_ACCOUNT = "GAMMA"

# (first name, last name, email user, workspace role, job)
PEOPLE = [
    ("Admin", "Prova", "admin", ADMIN, "Amministratore"),
    ("Anna", "Prova", "anna", ADMIN, "Account e project manager"),
    ("Bruno", "Prova", "bruno", MEMBER, "Social media manager"),
    ("Carla", "Prova", "carla", MEMBER, "Grafica"),
    ("Dario", "Prova", "dario", MEMBER, "Videomaker"),
    ("Elena", "Prova", "elena", MEMBER, "Editor video"),
    ("Fabio", "Ospite", "fabio", GUEST, "Cliente finto"),
]

# (identifier, name, description, members by email user, labels, title templates)
SOCIAL_TITLES = [
    "Reel {tema}",
    "Carosello {tema}",
    "Post {tema}",
    "Copertina reel {tema}",
    "Script reel {tema}",
    "Stories {tema}",
]
PROJECTS = [
    (
        "ALFA",
        "Alfa Biscotti: social",
        "Gestione dei social di Alfa Biscotti (cliente inventato).",
        ["anna", "bruno", "carla", "dario", "elena", "fabio"],
        ["Instagram", "TikTok", "Facebook"],
        SOCIAL_TITLES,
    ),
    (
        "BETA",
        "Beta Moda: social",
        "Gestione dei social di Beta Moda (cliente inventato).",
        ["anna", "bruno", "carla", "dario", "elena"],
        ["Instagram", "LinkedIn", "Newsletter"],
        SOCIAL_TITLES,
    ),
    (
        "GAMMA",
        "Gamma Palestre: sito",
        "Nuovo sito di Gamma Palestre (cliente inventato).",
        ["anna", "carla"],
        ["Design", "Testi", "Sviluppo"],
        [
            "Wireframe {tema}",
            "Testi pagina {tema}",
            "Design pagina {tema}",
            "Sviluppo pagina {tema}",
            "Controllo bug {tema}",
        ],
    ),
    (
        "DELTA",
        "Delta Vini: brand",
        "Brand completo di Delta Vini (cliente inventato).",
        ["anna", "carla"],
        ["Logo", "Immagine coordinata", "Brand manual"],
        [
            "Moodboard {tema}",
            "Proposta logo {tema}",
            "Palette colori {tema}",
            "Biglietti da visita {tema}",
            "Brand manual: capitolo {tema}",
        ],
    ),
    (
        "VIDEO",
        "Produzione video (prova)",
        "Tutti i video da girare e montare, di più clienti inventati.",
        ["anna", "bruno", "dario", "elena"],
        ["Riprese", "Montaggio", "Copertina"],
        [
            "Riprese {tema}",
            "Montaggio reel {tema}",
            "Montaggio video lungo {tema}",
            "Color correction {tema}",
            "Sottotitoli {tema}",
        ],
    ),
    (
        "INT",
        "Interno (prova)",
        "Lavori interni dell'agenzia, inventati.",
        ["anna", "bruno", "carla", "dario", "elena"],
        ["Amministrazione", "Formazione", "Strumenti"],
        [
            "Aggiornare {tema}",
            "Preparare {tema}",
            "Riunione su {tema}",
            "Controllare {tema}",
        ],
    ),
]

THEMES = [
    "novità di stagione",
    "dietro le quinte",
    "evento di novembre",
    "offerta del mese",
    "presentazione team",
    "tutorial",
    "domande frequenti",
    "home",
    "chi siamo",
    "contatti",
    "listino",
    "calendario editoriale",
    "Natale",
    "Black Friday",
    "intervista",
]

# (name, code, color, project identifier or None, internal contact)
# Codes of four letters, as in the designs (rule of 22 October).
CLIENTS = [
    ("Alfa Biscotti", "ALFB", "#E5484D", "ALFA", "bruno"),
    ("Beta Moda", "BTMD", "#8E4EC6", "BETA", "bruno"),
    ("Gamma Palestre", "GMPL", "#46A758", "GAMMA", "anna"),
    ("Delta Vini", "DLTV", "#F59E0B", "DELTA", "anna"),
]
# The clients of Zeta3 Prova made before, with three letters, and their code of four (--codici-clienti).
FOUR_LETTER_CODES = {
    "Alfa Biscotti": "ALFB",
    "Beta Moda": "BTMD",
    "Delta Vini": "DLTV",
    "Gamma Palestre": "GMPL",
    "Epsilon Viaggi": "EPSV",
    "Zeta Collaudo": "ZCOL",
}
# Projects without a client: their work items get their own client.
PROJECTS_WITHOUT_CLIENT_WITH_OWN = ["VIDEO"]

PRIORITIES = ["urgent", "high", "medium", "low", "none"]
ISSUES_PER_PROJECT = 25

# A project with the Video template (assaggio B): roles, and tasks moved through their phases.
VIDEO_PROJECT = (
    "ALFV",
    "Alfa Biscotti: video",
    "Video e reel di Alfa Biscotti (cliente inventato), con il modello Video.",
    ["anna", "bruno", "carla", "dario", "elena", "fabio"],
)
VIDEO_ROLES = {
    "account": ["anna"],
    "social_media_manager": ["bruno"],
    "lead_videomaker": ["dario"],
    "videomaker": ["dario"],
    "editor": ["elena"],
    "revisore_interno": ["bruno", "admin"],
    "project_manager": ["anna"],
    "grafico": ["carla"],
}
VIDEO_PATH = ["script", "approvazione_script", "da_girare", "girato", "montaggio", "revisione_interna"]
# (title, priority, how many phases it went through, shooting day from today)
VIDEO_TASKS = [
    ("Reel novità di stagione", "medium", 1, 9),
    ("Reel dietro le quinte", "high", 2, 6),
    ("Reel offerta del mese", "high", 3, 2),
    ("Video intervista al fondatore", "urgent", 4, -1),
    ("Reel tutorial ricetta", "medium", 5, -3),
    ("Reel evento di novembre", "low", 6, -5),
]


class Command(BaseCommand):
    help = "Crea dati inventati per provare Atlante (mai dati veri)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--lavori-extra",
            type=int,
            default=0,
            help="Lavori inventati in più, divisi tra i progetti (per la prova di velocità).",
        )
        parser.add_argument(
            "--giornata-05",
            action="store_true",
            help="La giornata d'esempio della Home (Virginia, Alessandra, Davide...), sui dati di prova già creati.",
        )
        parser.add_argument(
            "--calendario-05",
            action="store_true",
            help="Il mese d'esempio dei calendari: le copertine finite da Elena, dopo la giornata d'esempio.",
        )
        parser.add_argument(
            "--codici-clienti",
            action="store_true",
            help="I codici dei clienti di Zeta3 Prova con quattro lettere, come nei disegni (ALFB, BTMD...).",
        )
        parser.add_argument(
            "--elenco-progetti",
            action="store_true",
            help=(
                "L'esempio dell'Elenco progetti: loghi inventati e il progetto Gamma Palestre · Brand, "
                "dopo la giornata d'esempio."
            ),
        )
        parser.add_argument(
            "--torna-rimandate",
            action="store_true",
            help=(
                "Le notifiche rimandate di Zeta3 Prova tornano adesso, senza aspettare il giorno scelto: "
                "per provare come tornano (scelta di Rick del 5 novembre)."
            ),
        )
        parser.add_argument(
            "--silenzio-assenso",
            action="store_true",
            help=(
                "Rimette DLVV-6 e ALFV-10 di Zeta3 Prova in «Silenzio-assenso da confermare», com'erano prima "
                "che una prova registrasse la risposta del cliente."
            ),
        )
        parser.add_argument(
            "--account-vecchi-progetti",
            action="store_true",
            help=(
                "Dà l'Account (Anna) ai progetti di Zeta3 Prova che non l'hanno, tranne uno lasciato senza per "
                "provare il riquadro «Progetti senza Account» della Home."
            ),
        )
        parser.add_argument(
            "--tipi-di-lavoro",
            action="store_true",
            help=(
                "Dà il tipo di lavoro del modello alle task di Zeta3 Prova che non ne hanno uno (quelle nate prima "
                "dei tipi di lavoro), così la Sfera le trova con il filtro Tipo di lavoro."
            ),
        )
        parser.add_argument(
            "--vista-produzione-video",
            action="store_true",
            help=(
                "Crea in Zeta3 Prova la vista della Sfera «Produzione video» (Tipo di lavoro Video, Colonne Fasi, "
                "Righe per Persona, le altre fasi chiuse), per chi vede la Sfera. Una volta sola."
            ),
        )
        parser.add_argument(
            "--progetto-video",
            action="store_true",
            help="Solo il progetto con il modello Video, sui dati di prova già creati.",
        )

    def handle(self, *args, **options):
        if os.environ.get("ATLANTE_AMBIENTE") != "prova":
            raise CommandError(
                "Rifiutato: questo comando gira solo con ATLANTE_AMBIENTE=prova. Non va mai usato su dati veri."
            )
        password = os.environ.get("ATLANTE_PASSWORD_PROVA", "")
        if len(password) < 12:
            raise CommandError("Manca ATLANTE_PASSWORD_PROVA (almeno 12 caratteri) in apps/api/.env.")

        instance = Instance.objects.first()
        if instance is None:
            raise CommandError("L'installazione non è ancora registrata: avvia prima il server.")

        if Workspace.objects.filter(slug=WORKSPACE_SLUG).exists():
            if options["giornata_05"]:
                workspace = Workspace.objects.get(slug=WORKSPACE_SLUG)
                if Project.objects.filter(workspace=workspace, identifier=example_day.PROJECTS[0][0]).exists():
                    raise CommandError("La giornata d'esempio della Home c'è già.")
                with transaction.atomic(), impersonate(workspace.owner):
                    people = example_day.build(workspace, rome_today(), password)
                self.stdout.write(
                    self.style.SUCCESS(
                        f"Creata la giornata d'esempio della Home: {len(people)} persone, "
                        f"{len(example_day.PROJECTS)} progetti, {len(example_day.TASKS)} task."
                    )
                )
                return
            if options["codici_clienti"]:
                workspace = Workspace.objects.get(slug=WORKSPACE_SLUG)
                changed = []
                with transaction.atomic():
                    for client in Client.objects.filter(workspace=workspace, name__in=FOUR_LETTER_CODES):
                        code = FOUR_LETTER_CODES[client.name]
                        if client.code != code:
                            changed.append(f"{client.code} → {code}")
                            client.code = code
                            client.save(update_fields=["code"])
                self.stdout.write(
                    self.style.SUCCESS(f"Codici dei clienti: {', '.join(changed) or 'già di quattro lettere'}.")
                )
                return
            if options["calendario_05"]:
                workspace = Workspace.objects.get(slug=WORKSPACE_SLUG)
                if not Project.objects.filter(workspace=workspace, identifier=example_day.PROJECTS[0][0]).exists():
                    raise CommandError("Prima serve la giornata d'esempio della Home (--giornata-05).")
                first = example_day.MONTH_OF_ELENA[0][1]
                if Issue.objects.filter(workspace=workspace, name=first).exists():
                    raise CommandError("Il mese d'esempio dei calendari c'è già.")
                with transaction.atomic(), impersonate(workspace.owner):
                    count = example_day.month_of_elena(workspace, rome_today())
                self.stdout.write(self.style.SUCCESS(f"Creato il mese d'esempio dei calendari: {count} task di Elena."))
                return
            if options["elenco_progetti"]:
                already = "nessuno, c'erano già"
                workspace = Workspace.objects.get(slug=WORKSPACE_SLUG)
                if not Project.objects.filter(workspace=workspace, identifier=example_day.PROJECTS[0][0]).exists():
                    raise CommandError("Prima serve la giornata d'esempio della Home (--giornata-05).")
                with transaction.atomic(), impersonate(workspace.owner):
                    given = example_projects.logos(workspace)
                    count = example_projects.brand_project(workspace, rome_today())
                    archived = example_projects.archived_project(workspace, rome_today())
                    social = example_projects.social_models(workspace)
                self.stdout.write(
                    self.style.SUCCESS(
                        f"Elenco progetti: loghi per {', '.join(given) or already}; "
                        f"{count} task nel progetto {example_projects.BRAND_PROJECT[1]}; "
                        f"{archived} task nel progetto archiviato {example_projects.ARCHIVED_PROJECT[1]}; "
                        f"modello dei post per {', '.join(social) or 'nessuno, lo avevano già'}."
                    )
                )
                return
            if options["torna_rimandate"]:
                workspace = Workspace.objects.get(slug=WORKSPACE_SLUG)
                now = timezone.now()
                put_off = Notification.objects.filter(workspace=workspace, snoozed_till__gt=now)
                who = sorted(set(put_off.values_list("receiver__first_name", flat=True)))
                # Only the time: they come back when the person opens Atlante, as at the day chosen.
                count = put_off.update(snoozed_till=now)
                self.stdout.write(
                    self.style.SUCCESS(
                        f"Notifiche rimandate che tornano adesso: {count}" + (f" ({', '.join(who)})." if who else ".")
                    )
                )
                return
            if options["silenzio_assenso"]:
                workspace = Workspace.objects.get(slug=WORKSPACE_SLUG)
                back, as_before = [], []
                for code, number, handle in SILENT_CONSENT_TASKS:
                    issue = Issue.objects.filter(
                        workspace=workspace, project__identifier=code, sequence_id=number
                    ).first()
                    executor = User.objects.filter(email=f"{handle}@{EMAIL_DOMAIN}").first()
                    if issue is None:
                        continue
                    (back if back_to_silent_consent(issue, executor) else as_before).append(f"{code}-{number}")
                self.stdout.write(
                    self.style.SUCCESS(
                        f"In silenzio-assenso da confermare: rimesse {', '.join(back) or 'nessuna'}"
                        + (f"; già a posto {', '.join(as_before)}." if as_before else ".")
                    )
                )
                return
            if options["account_vecchi_progetti"]:
                workspace = Workspace.objects.get(slug=WORKSPACE_SLUG)
                with transaction.atomic():
                    given = self._give_accounts(workspace)
                self.stdout.write(
                    self.style.SUCCESS(f"Account dato a: {', '.join(given) or 'nessuno, lo avevano già'}.")
                )
                return
            if options["tipi_di_lavoro"]:
                workspace = Workspace.objects.get(slug=WORKSPACE_SLUG)
                with transaction.atomic():
                    given = give_missing_work_types(workspace)
                self.stdout.write(self.style.SUCCESS(f"Tipo di lavoro dato a {given} task che non l'avevano."))
                return
            if options["vista_produzione_video"]:
                workspace = Workspace.objects.get(slug=WORKSPACE_SLUG)
                owner = User.objects.filter(email=f"rick@{EMAIL_DOMAIN}").first() or workspace.owner
                _, made = make_produzione_video(workspace, owner)
                self.stdout.write(
                    self.style.SUCCESS(
                        "Creata la vista «Produzione video»." if made else "La vista «Produzione video» c'è già."
                    )
                )
                return
            if options["progetto_video"]:
                workspace = Workspace.objects.get(slug=WORKSPACE_SLUG)
                if Project.objects.filter(workspace=workspace, identifier=VIDEO_PROJECT[0]).exists():
                    raise CommandError("Il progetto con il modello Video esiste già.")
                with transaction.atomic(), impersonate(workspace.owner):
                    count = self._create_video_project(workspace)
                self.stdout.write(self.style.SUCCESS(f"Creato il progetto con il modello Video e {count} task."))
                return
            if options["lavori_extra"]:
                workspace = Workspace.objects.get(slug=WORKSPACE_SLUG)
                with transaction.atomic(), impersonate(workspace.owner):
                    created = self._extra_issues(workspace, options["lavori_extra"])
                self.stdout.write(self.style.SUCCESS(f"Aggiunti {created} lavori inventati."))
                return
            workspace = Workspace.objects.get(slug=WORKSPACE_SLUG)
            if not Client.objects.filter(workspace=workspace).exists():
                # Data created before clients existed (piece 1): add only the clients.
                with transaction.atomic(), impersonate(workspace.owner):
                    count = self._create_clients(workspace)
                self.stdout.write(self.style.SUCCESS(f"Aggiunti {count} clienti inventati."))
                return
            raise CommandError(f"Lo spazio {WORKSPACE_SLUG} esiste già: i dati di prova sono già stati creati.")

        rng = random.Random(2026)
        with transaction.atomic():
            users = self._create_users(password)
            # Plane fills "created by" from the current user: act as the invented admin.
            with impersonate(users["admin"]):
                workspace, issue_count = self._create_everything(users, instance, rng, options)

        self.stdout.write(
            self.style.SUCCESS(
                f"Creati: spazio '{WORKSPACE_NAME}', {len(users)} persone, {len(PROJECTS)} progetti, "
                f"{issue_count} lavori. Accesso con le email @{EMAIL_DOMAIN} e la password di prova."
            )
        )

    def _create_everything(self, users, instance, rng, options):
        workspace = self._create_workspace(users)
        InstanceAdmin.objects.get_or_create(user=users["admin"], instance=instance, role=ADMIN)
        # Same flags Plane sets when the first admin completes the setup screens.
        instance.is_setup_done = True
        instance.is_signup_screen_visited = True
        instance.save()
        # Nobody signs up alone: people join only by invitation (zeta3-progetti#10).
        InstanceConfiguration.objects.update_or_create(
            key="ENABLE_SIGNUP", defaults={"value": "0", "category": "AUTHENTICATION", "is_encrypted": False}
        )
        for user in users.values():
            Profile.objects.filter(user=user).update(last_workspace_id=workspace.id)
        issue_count = 0
        for spec in PROJECTS:
            issue_count += self._create_project(workspace, users, spec, rng)
        self._create_clients(workspace)
        issue_count += self._create_video_project(workspace)
        self._give_accounts(workspace)
        if options["lavori_extra"]:
            issue_count += self._extra_issues(workspace, options["lavori_extra"])
        return workspace, issue_count

    def _give_accounts(self, workspace):
        """The Account for the projects that have none, where Anna is of the team; one stays without. Returns the
        names of the projects that got it. Nothing changes for a project that already has an Account."""
        anna = User.objects.filter(email=f"{ACCOUNT_OF_OLD_PROJECTS}@{EMAIL_DOMAIN}").first()
        if anna is None:
            return []
        with_account = set(
            ProjectRole.objects.filter(project__workspace=workspace, role="account").values_list(
                "project_id", flat=True
            )
        )
        hers = set(
            ProjectMember.objects.filter(
                project__workspace=workspace, member=anna, is_active=True, role__gt=GUEST
            ).values_list("project_id", flat=True)
        )
        given = []
        for project in Project.objects.filter(workspace=workspace).order_by("name"):
            if project.id in with_account or project.id not in hers:
                continue
            if project.identifier == PROJECT_LEFT_WITHOUT_ACCOUNT:
                continue
            ProjectRole.objects.create(project=project, role="account", member=anna)
            given.append(project.name)
        return given

    def _create_clients(self, workspace):
        members = {m.member.email.split("@")[0]: m.member for m in WorkspaceMember.objects.filter(workspace=workspace)}
        projects = {p.identifier: p for p in Project.objects.filter(workspace=workspace)}
        clients = []
        for name, code, color, identifier, contact in CLIENTS:
            client = Client.objects.create(
                workspace=workspace,
                name=name,
                code=code,
                color=color,
                internal_contact=members.get(contact),
                email=f"info@{code.lower()}.{EMAIL_DOMAIN}",
                internal_notes="Cliente inventato per la prova di Atlante.",
            )
            if identifier in projects:
                ProjectClient.objects.create(project=projects[identifier], client=client, workspace=workspace)
            clients.append(client)
        # In projects without a client, every work item belongs to one of the clients.
        for identifier in PROJECTS_WITHOUT_CLIENT_WITH_OWN:
            project = projects.get(identifier)
            if project is None:
                continue
            for i, issue in enumerate(Issue.issue_objects.filter(project=project).order_by("sequence_id")):
                IssueClient.objects.create(
                    issue=issue, client=clients[i % len(clients)], project=project, workspace=workspace
                )
        return len(clients)

    def _create_users(self, password):
        users = {}
        for first, last, handle, _role, _job in PEOPLE:
            user = User(
                email=f"{handle}@{EMAIL_DOMAIN}",
                username=uuid.uuid4().hex,
                first_name=first,
                last_name=last,
                display_name=handle,
                is_active=True,
                is_email_verified=True,
                is_password_autoset=False,
                user_timezone="Europe/Rome",
            )
            user.set_password(password)
            user.save()
            Profile.objects.create(
                user=user,
                is_onboarded=True,
                is_tour_completed=True,
                is_navigation_tour_completed=True,
                onboarding_step={
                    "profile_complete": True,
                    "workspace_create": True,
                    "workspace_invite": True,
                    "workspace_join": True,
                },
                language="it",
                start_of_the_week=Profile.MONDAY,
                billing_address_country="ITALY",
            )
            users[handle] = user
        return users

    def _create_workspace(self, users):
        workspace = Workspace.objects.create(
            name=WORKSPACE_NAME,
            slug=WORKSPACE_SLUG,
            owner=users["admin"],
            timezone="Europe/Rome",
            organization_size="2-10",
        )
        for _first, _last, handle, role, job in PEOPLE:
            WorkspaceMember.objects.create(
                workspace=workspace,
                member=users[handle],
                role=role,
                company_role=job,
            )
        return workspace

    def _new_project(self, workspace, users, identifier, name, description, member_handles):
        admin = users["admin"]
        project = Project.objects.create(
            workspace=workspace,
            name=name,
            identifier=identifier,
            description=description,
            network=2,
            project_lead=users["anna"],
            timezone="Europe/Rome",
            module_view=True,
            cycle_view=False,
            issue_views_view=True,
            page_view=True,
            intake_view=True,
        )
        ProjectIdentifier.objects.create(name=identifier, project=project, workspace=workspace)
        # The box of Richieste in arrivo, as Plane creates it from the settings (zeta3-progetti#59).
        ensure_intake_box(project)

        ProjectMember.objects.create(project=project, member=admin, role=ADMIN, workspace=workspace)
        roles = {handle: role for _f, _l, handle, role, _j in PEOPLE}
        for handle in member_handles:
            ProjectMember.objects.create(project=project, member=users[handle], role=roles[handle], workspace=workspace)

        states = State.objects.bulk_create(
            [
                State(
                    name=state["name"],
                    color=state["color"],
                    project=project,
                    sequence=state["sequence"],
                    workspace=workspace,
                    group=state["group"],
                    default=state.get("default", False),
                    created_by=admin,  # bulk_create skips save(): set it here
                )
                for state in DEFAULT_STATES
            ]
        )
        return project, states

    def _create_project(self, workspace, users, spec, rng):
        identifier, name, description, member_handles, label_names, titles = spec
        admin = users["admin"]
        roles = {handle: role for _f, _l, handle, role, _j in PEOPLE}
        project, states = self._new_project(workspace, users, identifier, name, description, member_handles)
        visible_states = [s for s in states if s.group != "triage"]

        labels = [
            Label.objects.create(
                name=label_name,
                project=project,
                workspace=workspace,
                color=rng.choice(["#E5484D", "#3E63DD", "#46A758", "#F59E0B", "#8E4EC6"]),
            )
            for label_name in label_names
        ]

        workers = [users[h] for h in member_handles if roles[h] != GUEST]
        today = timezone.now().date()
        created = []
        for _ in range(ISSUES_PER_PROJECT):
            created.append(
                self._create_issue(project, workspace, admin, visible_states, labels, workers, titles, today, rng)
            )
        # A few sub-items, to test parents and children.
        for parent in created[:4]:
            for step in ("bozza", "revisione"):
                child = self._create_issue(
                    project, workspace, admin, visible_states, labels, workers, titles, today, rng
                )
                child.name = f"{parent.name}: {step}"
                child.parent = parent
                child.save()
        return ISSUES_PER_PROJECT + 8

    def _create_video_project(self, workspace):
        users = {
            m.member.email.split("@")[0]: m.member
            for m in WorkspaceMember.objects.filter(workspace=workspace).select_related("member")
        }
        identifier, name, description, member_handles = VIDEO_PROJECT
        project, _ = self._new_project(workspace, users, identifier, name, description, member_handles)
        apply_template(project, "video")
        for role, handles in VIDEO_ROLES.items():
            for handle in handles:
                ProjectRole.objects.create(project=project, role=role, member=users[handle])
        client = Client.objects.filter(workspace=workspace, code="ALF").first()
        if client is not None:
            ProjectClient.objects.create(project=project, client=client, workspace=workspace)
        phases = {b.phase: b.state for b in PhaseBinding.objects.filter(project=project).select_related("state")}
        today = rome_today()
        for title, priority, steps, shooting in VIDEO_TASKS:
            issue = Issue.objects.create(
                project=project,
                workspace=workspace,
                name=title,
                description_html="<p>Video inventato per la prova del modello Video.</p>",
                state=phases[VIDEO_PATH[0]],
                priority=priority,
            )
            TaskDate.objects.create(issue=issue, kind="riprese", day=today + timedelta(days=shooting))
            TaskDate.objects.create(issue=issue, kind="pubblicazione", day=today + timedelta(days=shooting + 12))
            enter_phase(issue, created=True)
            # Every move runs the phase rule, as when someone drags the card.
            for phase in VIDEO_PATH[1:steps]:
                issue.state = phases[phase]
                issue.save()
        return len(VIDEO_TASKS)

    def _create_issue(self, project, workspace, creator, states, labels, workers, titles, today, rng):
        start = today + timedelta(days=rng.randint(-20, 10))
        issue = Issue.objects.create(
            project=project,
            workspace=workspace,
            name=rng.choice(titles).format(tema=rng.choice(THEMES)),
            description_html="<p>Lavoro inventato per la prova di Atlante.</p>",
            state=rng.choice(states),
            priority=rng.choice(PRIORITIES),
            start_date=start,
            target_date=start + timedelta(days=rng.randint(1, 14)),
        )
        for assignee in rng.sample(workers, k=min(len(workers), rng.choice([1, 1, 2]))):
            IssueAssignee.objects.create(issue=issue, assignee=assignee, project=project, workspace=workspace)
        if labels and rng.random() < 0.7:
            IssueLabel.objects.create(issue=issue, label=rng.choice(labels), project=project, workspace=workspace)
        return issue

    def _extra_issues(self, workspace, count):
        rng = random.Random(count)
        admin = workspace.owner
        today = timezone.now().date()
        projects = list(Project.objects.filter(workspace=workspace))
        specs = {spec[0]: spec for spec in PROJECTS}
        for i in range(count):
            project = projects[i % len(projects)]
            spec = specs.get(project.identifier)
            titles = spec[5] if spec else SOCIAL_TITLES
            states = list(State.objects.filter(project=project))
            labels = list(Label.objects.filter(project=project))
            workers = [
                m.member
                for m in ProjectMember.objects.filter(project=project, is_active=True).select_related("member")
                if m.role != GUEST
            ]
            self._create_issue(project, workspace, admin, states, labels, workers, titles, today, rng)
        return count
