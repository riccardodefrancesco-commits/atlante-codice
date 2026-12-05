# Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""The example day of the designs of the Home (compito 03, pezzo 2; design-system/sorgenti/gen09.py of
zeta3-progetti): Virginia who edits, Alessandra who follows the clients, Davide who coordinates, with Marco,
Elena, Giulia and Rick, on the week of a Monday. Only invented people and works: the Mac's Zeta3 Prova
(python manage.py atlante_dati_prova --giornata-05) and the tests of the checks of piece 2."""

import uuid
from datetime import datetime, time, timedelta

from django.utils import timezone

from plane.atlante import approvals
from plane.atlante.models import (
    Client,
    ClientApproval,
    PartDone,
    PhaseBinding,
    ProjectClient,
    ProjectRole,
    TaskDate,
    TaskRole,
    TaskType,
)
from plane.atlante.phases import ROME, _set_executors, apply_template, as_on, automation_user, enter_phase
from plane.atlante.working_days import add_working_days
from plane.db.models import (
    Issue,
    IssueActivity,
    IssueComment,
    Notification,
    Profile,
    Project,
    ProjectIdentifier,
    ProjectMember,
    User,
    WorkspaceMember,
)

ADMIN, MEMBER = 20, 15
EMAIL_DOMAIN = "esempio.it"
PEOPLE = [  # handle, first name, workspace role
    ("virginia", "Virginia", MEMBER),
    ("marco", "Marco", MEMBER),
    ("giulia", "Giulia", MEMBER),
    ("alessandra", "Alessandra", MEMBER),
    ("davide", "Davide", MEMBER),
    ("rick", "Rick", ADMIN),
    ("elena", "Elena", MEMBER),
]
CLIENTS = [  # name, code (when it does not exist yet), color
    ("Alfa Biscotti", "ALFB", "#E5484D"),
    ("Delta Vini", "DLTV", "#3E63DD"),
    ("Beta Moda", "BTMD", "#8E4EC6"),
    ("Gamma Palestre", "GMPL", "#46A758"),
]
EVERY_PROJECT = {"account": ["alessandra"], "project_manager": ["davide"], "revisore_interno": ["rick"]}
# The projects "· Social" have the model of the posts, kind Social, as in the list of projects (prova del pezzo 6);
# the others the model Video. Their tasks keep their kind of work (a reel stays a Video) and go to the phases of the
# posts: the editing and the covers are made "In grafica", the script is the "Struttura del post".
SOCIAL = frozenset(("ALBS", "BTMS"))
POST_PHASES = {
    "script": "struttura",
    "approvazione_script": "approvazione_struttura",
    "da_girare": "grafica",
    "girato": "grafica",
    "montaggio": "grafica",
    "grafica_copertina": "grafica",
}


def template_of(code):
    return "post" if code in SOCIAL else "video"


def phase_in(code, phase):
    """The phase of the example in the model of the project."""
    return POST_PHASES.get(phase, phase) if code in SOCIAL else phase


PROJECTS = [  # code, name, client, roles besides EVERY_PROJECT
    (
        "ALBV",
        "Alfa Biscotti · Video",
        "Alfa Biscotti",
        {
            "editor": ["virginia"],
            "lead_videomaker": ["marco"],
            "videomaker": ["marco"],
            "social_media_manager": ["giulia"],
            "grafico": ["elena"],
        },
    ),
    (
        "ALBS",
        "Alfa Biscotti · Social",
        "Alfa Biscotti",
        {"editor": ["virginia"], "social_media_manager": ["giulia"], "grafico": ["elena"]},
    ),
    # No editor: "Montaggio reel vendemmia" is to assign.
    (
        "DLVV",
        "Delta Vini · Video",
        "Delta Vini",
        {
            "lead_videomaker": ["marco"],
            "videomaker": ["marco"],
            "social_media_manager": ["giulia"],
            "grafico": ["elena"],
        },
    ),
    (
        "BTMS",
        "Beta Moda · Social",
        "Beta Moda",
        {"editor": ["virginia", "elena"], "social_media_manager": ["giulia"], "grafico": ["elena"]},
    ),
    (
        "GMPV",
        "Gamma Palestre · Video",
        "Gamma Palestre",
        {
            "editor": ["marco"],
            "lead_videomaker": ["marco"],
            "videomaker": ["marco"],
            "social_media_manager": ["giulia"],
        },
    ),
]
# (project, title, phase, delivery: days from Monday or None, executors chosen on the task, urgency, extra)
# Tuesday is the day of the designs (27 October 2026).
TASKS = [
    # Virginia: one late since Monday, two today, an urgent one tomorrow, two on Friday, two next week.
    ("ALBV", "Montaggio intervista chef", "montaggio", 0, ["virginia"], "medium", {"changes": 2}),
    ("DLVV", "Montaggio reel listino", "montaggio", 1, ["virginia"], "medium", {}),
    ("ALBS", "Montaggio stories evento", "montaggio", 1, ["virginia"], "medium", {}),
    ("ALBV", "Reel tutorial ricetta", "montaggio", 2, ["virginia"], "urgent", {"published": 9}),
    ("ALBV", "Reel dietro le quinte", "revisione_interna", 4, ["virginia"], "medium", {"published": 11}),
    ("BTMS", "Video backstage sfilata", "montaggio", 4, ["virginia"], "medium", {"published": 8}),
    ("ALBV", "Sottotitoli in inglese", "montaggio", 7, ["virginia"], "low", {}),
    ("GMPV", "Reel apertura palestra", "montaggio", 8, ["virginia"], "medium", {}),
    (
        "ALBV",
        "Montaggio reel ricetta d'autunno",
        "revisione_interna",
        14,
        ["virginia"],
        "medium",
        {"done_today": (10, 5)},
    ),
    # Marco: the shooting on Tuesday, an editing on Friday.
    ("GMPV", "Riprese palestra centro", "da_girare", 1, None, "high", {"shooting": 1}),
    ("GMPV", "Montaggio spot palestra", "montaggio", 4, ["marco"], "medium", {}),
    # Elena: two covers on Tuesday, three works on Wednesday (full), one on Thursday, one on Friday.
    ("DLVV", "Copertina reel listino", "grafica_copertina", 1, None, "medium", {"cover_of": "Montaggio reel listino"}),
    (
        "ALBS",
        "Grafiche evento autunno",
        "grafica_copertina",
        1,
        None,
        "medium",
        {"cover_of": "Montaggio stories evento"},
    ),
    ("ALBV", "Copertina reel tutorial", "grafica_copertina", 2, None, "urgent", {"cover_of": "Reel tutorial ricetta"}),
    ("BTMS", "Montaggio lookbook autunno", "montaggio", 2, ["elena"], "medium", {}),
    ("BTMS", "Montaggio reel saldi", "montaggio", 2, ["elena"], "medium", {}),
    ("BTMS", "Montaggio intervista stilista", "montaggio", 3, ["elena"], "medium", {}),
    (
        "BTMS",
        "Copertina backstage sfilata",
        "grafica_copertina",
        4,
        None,
        "medium",
        {"cover_of": "Video backstage sfilata"},
    ),
    # Giulia.
    ("GMPV", "Post apertura palestra", "pubblicazione", 0, None, "medium", {"published": 0}),
    ("ALBS", "Caroselli ricette", "script", 1, None, "medium", {}),
    ("DLVV", "Script reel vendemmia", "script", 2, None, "medium", {}),
    ("BTMS", "Script intervista stilista", "script", 2, None, "medium", {}),
    ("ALBV", "Script spot di Natale", "script", 2, None, "medium", {}),
    ("BTMS", "Script reel saldi", "script", 3, None, "medium", {}),
    ("DLVV", "Post degustazione", "pubblicazione", 3, None, "medium", {"published": 3}),
    ("GMPV", "Script tutorial allenamento", "script", 4, None, "medium", {}),
    # Alessandra: two scripts to send to the client, her own scripts, the works waiting for the client.
    ("DLVV", "Approvazione script reel listino", "approvazione_script", 0, None, "medium", {}),
    ("ALBV", "Reel novità di novembre", "approvazione_script", 1, None, "medium", {}),
    ("ALBS", "Piano editoriale di novembre", "script", 1, ["alessandra"], "urgent", {}),
    ("ALBS", "Calendario post di dicembre", "script", 3, ["alessandra"], "medium", {}),
    ("BTMS", "Brief sfilata primavera", "script", 4, ["alessandra"], "medium", {}),
    # Sent to the client: the delivery is the client's last day, 15 days after the sending (so "Spot panettone",
    # sent 16 days ago, is late since yesterday and its silent consent is to confirm).
    ("ALBV", "Spot panettone", "approvazione_cliente", None, None, "medium", {"sent": 16}),
    ("DLVV", "Reel listino autunno", "approvazione_cliente", None, None, "medium", {"sent": 6}),
    ("GMPV", "Presentazione nuovo sito", "approvazione_cliente", None, None, "medium", {"sent": 3, "consent": True}),
    # To assign: Delta Vini has no editor.
    ("DLVV", "Montaggio reel vendemmia", "montaggio", None, None, "high", {}),
]
# What Virginia finished before today: (title, days before Tuesday). The first ones of the month and of the one before.
DONE_BEFORE = [
    ("Montaggio intervista enologo", 4),
    ("Reel offerta di Natale", 5),
    ("Montaggio reel vendemmia 2025", 12),
    ("Montaggio stories estate", 33),
    ("Reel ricette d'estate", 38),
]


def moment(day, hour, minute):
    return datetime.combine(day, time(hour, minute), tzinfo=ROME)


def on(today_day, offset):
    """The day `offset` days after the designs' Monday, counted in working days from today (the designs'
    Tuesday): 0 is the working day before, 1 today, 2 the next one, 7 the Monday after."""
    return add_working_days(today_day, (offset // 7) * 5 + offset % 7 - 1)


def ready(user, workspace):
    """As the other invented people: Plane's welcome and tour already done, Italian, the week from Monday."""
    Profile.objects.update_or_create(
        user=user,
        defaults={
            "is_onboarded": True,
            "is_tour_completed": True,
            "is_navigation_tour_completed": True,
            "onboarding_step": {
                "profile_complete": True,
                "workspace_create": True,
                "workspace_invite": True,
                "workspace_join": True,
            },
            "language": "it",
            "start_of_the_week": Profile.MONDAY,
            "last_workspace_id": workspace.id,
        },
    )


def people(workspace, password=None):
    """The people of the day, created once with the invented emails; Elena may already be there."""
    result = {}
    for handle, first_name, role in PEOPLE:
        email = f"{handle}@{EMAIL_DOMAIN}"
        user = User.objects.filter(email=email).first()
        if user is None:
            user = User(
                email=email,
                username=uuid.uuid4().hex,
                first_name=first_name,
                last_name="Prova",
                display_name=handle,
                is_active=True,
                is_email_verified=True,
                is_password_autoset=False,
                user_timezone="Europe/Rome",
            )
            if password:
                user.set_password(password)
            user.save()
            ready(user, workspace)
        WorkspaceMember.objects.get_or_create(workspace=workspace, member=user, defaults={"role": role})
        result[handle] = user
    return result


def clients(workspace):
    result = {}
    for name, code, color in CLIENTS:
        client = Client.objects.filter(workspace=workspace, name=name).first()
        if client is None:
            client = Client.objects.create(workspace=workspace, name=name, code=code, color=color)
        result[name] = client
    return result


def project(workspace, owner, code, name, client, team, roles):
    created = Project.objects.create(workspace=workspace, name=name, identifier=code, network=2, created_by=owner)
    ProjectIdentifier.objects.create(name=code, project=created, workspace=workspace)
    for user in team.values():
        role = ADMIN if user == owner else MEMBER
        ProjectMember.objects.create(project=created, member=user, role=role, workspace=workspace)
    # The roles stay also where the model of the posts has none: Virginia and Elena edit the reels of the Social
    # projects, so "Assegna" proposes them as editors.
    apply_template(created, template_of(code))
    for role, handles in {**EVERY_PROJECT, **roles}.items():
        for handle in handles:
            ProjectRole.objects.create(project=created, role=role, member=team[handle])
    ProjectClient.objects.create(project=created, client=client, workspace=workspace)
    return created


def states_of(project_row):
    return {b.phase: b.state for b in PhaseBinding.objects.filter(project=project_row).select_related("state")}


def build(workspace, tuesday, password=None):
    """The example week around `tuesday`, the day that is today. Returns the people by handle."""
    started = timezone.now()
    team = people(workspace, password)
    owner = team["alessandra"]
    by_name = clients(workspace)
    projects = {
        code: project(workspace, owner, code, name, by_name[client], team, roles)
        for code, name, client, roles in PROJECTS
    }
    phases = {code: states_of(row) for code, row in projects.items()}
    made = {}
    with as_on(tuesday):
        for code, title, phase, due, executors, priority, extra in TASKS:
            made[title] = task(
                workspace,
                projects[code],
                phases[code],
                title,
                phase_in(code, phase),
                due,
                executors,
                priority,
                extra,
                team,
                made,
                tuesday,
            )
    finished_before(workspace, projects, phases, team, tuesday)
    # The moves of the preparation sent their notices now: they are old news. The ones of the day follow.
    Notification.objects.filter(workspace=workspace, created_at__gte=started).update(read_at=timezone.now())
    notices(workspace, team, made, tuesday)
    return team


def task(workspace, project_row, phases, title, phase, due, executors, priority, extra, team, made, tuesday):
    parent = made.get(extra.get("cover_of"))
    work = "montaggio" if "montaggio" in phases else "grafica"
    first = work if phase in ("revisione_interna",) else phase
    issue = Issue.objects.create(
        project=project_row,
        workspace=workspace,
        name=title,
        state=phases[first],
        priority=priority,
        parent=parent,
        description_html="<p>Task inventata per la giornata d'esempio della Home.</p>",
    )
    TaskType.objects.create(issue=issue, kind="copertina" if parent else "video")
    if "shooting" in extra:
        TaskDate.objects.create(issue=issue, kind="riprese", day=on(tuesday, extra["shooting"]))
    if "published" in extra:
        TaskDate.objects.create(issue=issue, kind="pubblicazione", day=on(tuesday, extra["published"]))
    for handle in executors or []:
        if phase in ("montaggio", "revisione_interna"):
            TaskRole.objects.create(issue=issue, role="editor", member=team[handle])
    # Not created=True: the covers are only the ones of the list.
    enter_phase(issue)
    if executors and first not in ("montaggio",):
        _set_executors(issue, [team[handle].id for handle in executors])
    if first != phase:
        before = timezone.now()
        issue.state = phases[phase]
        issue.save()
        when = moment(tuesday, *extra["done_today"]) if "done_today" in extra else moment(on(tuesday, 0), 15, 30)
        PartDone.objects.filter(issue=issue, created_at__gte=before).update(created_at=when)
    if due is not None:
        Issue.objects.filter(pk=issue.pk).update(target_date=on(tuesday, due))
    if extra.get("changes"):
        approval_state = phases["approvazione_cliente"]
        for number in range(1, extra["changes"] + 1):
            ClientApproval.objects.create(
                issue=issue,
                state=approval_state,
                phase="approvazione_cliente",
                status=ClientApproval.CHANGES,
                round=number,
                counts_round=True,
                next_state=phases["montaggio"],
                decided_at=timezone.now(),
            )
    if "sent" in extra:
        approval = approvals.open_approval(issue)
        if extra.get("consent"):
            approval.consent = True
            approval.save(update_fields=["consent"])
        with as_on(tuesday - timedelta(days=extra["sent"])):
            approvals.send(issue, approval, team["alessandra"])
    issue.refresh_from_db()
    return issue


def finished_before(workspace, projects, phases, team, tuesday):
    """Virginia's done works of the last weeks: edited by her, then closed."""
    for title, days in DONE_BEFORE:
        project_row = projects["ALBV"]
        issue = Issue.objects.create(
            project=project_row, workspace=workspace, name=title, state=phases["ALBV"]["montaggio"], priority="medium"
        )
        TaskType.objects.create(issue=issue, kind="video")
        TaskRole.objects.create(issue=issue, role="editor", member=team["virginia"])
        enter_phase(issue)
        before = timezone.now()
        issue.state = phases["ALBV"]["fatto"]
        issue.save()
        PartDone.objects.filter(issue=issue, created_at__gte=before).update(
            created_at=moment(tuesday - timedelta(days=days), 11, 0)
        )


# Elena's month, for the calendars (compito 03, pezzo 3; gen10.py shows Edoardo, who does the graphics): the covers
# and graphics she finished in the last weeks, one or two a day, then closed. (project, title, working days before
# today when she finished, working days after it to the publication)
MONTH_OF_ELENA = [
    ("DLVV", "Copertina reel vendemmia", 23, 2),
    ("ALBS", "Carosello ricette di settembre", 22, 2),
    ("ALBS", "Grafiche menù d'autunno", 21, 3),
    ("BTMS", "Locandina sfilata d'autunno", 20, 2),
    ("DLVV", "Banner newsletter ottobre", 19, 1),
    ("ALBV", "Copertina reel offerta", 19, 2),
    ("BTMS", "Carosello sfilata", 18, 2),
    ("DLVV", "Copertina reel cantina", 17, 3),
    ("BTMS", "Stories evento moda", 15, 1),
    ("ALBV", "Copertina reel ricetta", 15, 2),
    ("DLVV", "Copertina intervista enologo", 14, 2),
    ("ALBS", "Grafiche fiera d'autunno", 13, 2),
    ("DLVV", "Icone sito cantina", 12, 3),
    ("ALBV", "Copertina reel ricetta d'autunno", 11, 2),
    ("BTMS", "Locandina sfilata", 10, 1),
    ("BTMS", "Post lancio collezione", 10, 2),
    ("ALBS", "Copertina stories evento", 9, 2),
    ("DLVV", "Banner listino autunno", 8, 2),
    ("ALBV", "Copertina offerta di Natale", 6, 3),
    ("BTMS", "Grafiche Black Friday", 5, 2),
    ("BTMS", "Post orari negozio", 5, 3),
]


def month_of_elena(workspace, today):
    """The covers of MONTH_OF_ELENA, on the projects of the example day: made by Elena, closed in Fatto on the day
    she finished them. Returns how many."""
    elena = User.objects.get(email=f"elena@{EMAIL_DOMAIN}")
    codes = {code for code, *_ in MONTH_OF_ELENA}
    projects = {code: Project.objects.get(workspace=workspace, identifier=code) for code in codes}
    phases = {code: states_of(row) for code, row in projects.items()}
    for code, title, before, published in MONTH_OF_ELENA:
        finished = add_working_days(today, -before)
        issue = Issue.objects.create(
            project=projects[code],
            workspace=workspace,
            name=title,
            state=phases[code][phase_in(code, "grafica_copertina")],
            priority="medium",
            description_html="<p>Task inventata per il mese d'esempio dei calendari.</p>",
        )
        TaskType.objects.create(issue=issue, kind="copertina")
        TaskDate.objects.create(issue=issue, kind="pubblicazione", day=add_working_days(finished, published))
        enter_phase(issue)
        _set_executors(issue, [elena.id])
        Issue.objects.filter(pk=issue.pk).update(target_date=finished)
        issue.refresh_from_db()
        before_move = timezone.now()
        issue.state = phases[code]["fatto"]
        issue.save()
        PartDone.objects.filter(issue=issue, created_at__gte=before_move).update(created_at=moment(finished, 16, 0))
    return len(MONTH_OF_ELENA)


def notices(workspace, team, made, tuesday):
    """Virginia's "Ti chiedono": a task given to her yesterday, the client's corrections, a mention today."""
    virginia, yesterday = team["virginia"], on(tuesday, 0)
    bot = automation_user()

    from plane.atlante.notices import tag
    from plane.atlante.notifications_page import kind_of_notification

    def notice(issue, actor, sender, activity, when, title):
        row = Notification.objects.create(
            workspace=workspace,
            project=issue.project,
            receiver=virginia,
            triggered_by=actor,
            sender=sender,
            entity_identifier=issue.id,
            entity_name="issue",
            title=title,
            data={
                "issue": {
                    "id": str(issue.id),
                    "name": issue.name,
                    "identifier": issue.project.identifier,
                    "sequence_id": issue.sequence_id,
                    "state_name": issue.state.name,
                    "state_group": issue.state.group,
                },
                "issue_activity": {
                    "verb": "updated",
                    "actor": str(actor.id),
                    "issue_comment": "",
                    "old_value": "",
                    "old_identifier": None,
                    **activity,
                },
            },
        )
        # With its type and client, as the real ones (notices.py).
        data = {**row.data, "atlante": tag(issue, kind_of_notification(row))}
        Notification.objects.filter(pk=row.pk).update(created_at=when, data=data)

    backstage = made["Video backstage sfilata"]
    notice(
        backstage,
        team["alessandra"],
        "in_app:issue_activities:assigned",
        {"id": None, "field": "assignees", "new_value": "virginia", "new_identifier": str(virginia.id)},
        moment(yesterday, 17, 40),
        "Alessandra ti ha assegnato la task",
    )
    chef = made["Montaggio intervista chef"]
    notice(
        chef,
        bot,
        "in_app:issue_activities:assigned",
        {"id": None, "field": "atlante_client_changes", "new_value": "3 correzioni", "new_identifier": None},
        moment(yesterday, 16, 2),
        "Il cliente ha chiesto 3 correzioni",
    )
    stories = made["Montaggio stories evento"]
    comment = IssueComment.objects.create(
        issue=stories,
        project=stories.project,
        workspace=workspace,
        actor=team["elena"],
        comment_html="<p>I file nuovi sono in Materiali</p>",
    )
    activity = IssueActivity.objects.create(
        issue=stories,
        project=stories.project,
        workspace=workspace,
        actor=team["elena"],
        verb="created",
        field="comment",
        issue_comment=comment,
        comment="created a comment",
    )
    notice(
        stories,
        team["elena"],
        "in_app:issue_activities:mentioned",
        {"id": str(activity.id), "field": "comment", "new_value": "", "new_identifier": None},
        moment(tuesday, 9, 12),
        "Elena ti ha menzionato",
    )
