# Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""The client and the publication date inside Plane's work item lists.

Plane's grouper (plane/utils/grouper.py) calls these functions, so every list
that goes through it (project, cycle, module, archived, profile work items)
returns `atlante_client_id`, which it can be grouped by (group_by=atlante_client_id),
`atlante_publish_date`, the second date of every task (Rick, 22 October), and
`atlante_work_type`, the kind of work.

The new board card (screen 5, release 0.4) shows at most one label, so the lists also carry what it
needs: the client's approval in the task's phase (status, explicit yes, last day), the revision rounds
asked and included, and the reviewers who marked "Visto" in the open internal review, with the reviewers who
have to look ("Visto N di M" counts them, not who corrects: rules reviewer, 9 November, point 3).
"""

from django.contrib.postgres.expressions import ArraySubquery
from django.contrib.postgres.fields import ArrayField
from django.db.models import (
    BooleanField,
    Case,
    CharField,
    Count,
    DateField,
    Exists,
    F,
    IntegerField,
    OuterRef,
    Subquery,
    UUIDField,
    Value,
    When,
)
from django.db.models.functions import Coalesce

from plane.atlante.models import (
    Client,
    ClientApproval,
    InternalReview,
    IssueClient,
    PhaseBinding,
    ProjectClient,
    ProjectRole,
    ReviewSeen,
    TaskCopy,
    TaskDate,
    TaskRole,
    TaskType,
)
from plane.atlante.project_templates import RESPONSIBLE, RESPONSIBLE_ROLE, REVIEWER_ROLE, ROLE_CHOSEN_IN
from plane.db.models import ProjectMember, User

CLIENT_FIELD = "atlante_client_id"
# Who made the task with "Duplica", while nobody has worked on it: for that person the menu has "Annulla la copia".
COPY_FIELD = "atlante_copy_by"
PUBLISH_FIELD = "atlante_publish_date"
WORK_TYPE_FIELD = "atlante_work_type"
APPROVAL_FIELD = "atlante_approval_due"
# For the label of the board card (screen 5).
APPROVAL_STATUS_FIELD = "atlante_approval_status"
APPROVAL_CONSENT_FIELD = "atlante_approval_consent"
ROUNDS_USED_FIELD = "atlante_rounds_used"
ROUNDS_INCLUDED_FIELD = "atlante_rounds_included"
REVIEW_OPEN_FIELD = "atlante_review_open"
SEEN_FIELD = "atlante_seen_ids"
REVIEWERS_FIELD = "atlante_reviewer_ids"
# The role still to choose on the task in its phase ("editor" in Girato): the card says "Scegli editor e urgenza".
CHOOSE_FIELD = "atlante_choose_role"
# The lists of people: sent as texts where Plane's rows do not do it by themselves.
PEOPLE_FIELDS = (SEEN_FIELD, REVIEWERS_FIELD)
TEAM_ROLE = 15  # project members and admins, never guests (as phases.TEAM_ROLE)
CARD_FIELDS = (
    APPROVAL_STATUS_FIELD,
    APPROVAL_CONSENT_FIELD,
    ROUNDS_USED_FIELD,
    ROUNDS_INCLUDED_FIELD,
    REVIEW_OPEN_FIELD,
    SEEN_FIELD,
    REVIEWERS_FIELD,
    CHOOSE_FIELD,
)
# The fields Atlante adds to every task in the lists.
LIST_FIELDS = (CLIENT_FIELD, PUBLISH_FIELD, WORK_TYPE_FIELD, APPROVAL_FIELD, COPY_FIELD, *CARD_FIELDS)
# A task without client: the usual contract (approvals.DEFAULT_ROUNDS).
DEFAULT_ROUNDS = 2

# Fixed names added to Plane's security allowlist of grouping fields (GHSA-wwgj-929g-42cm).
ATLANTE_GROUP_BY_ALLOWLIST = frozenset({CLIENT_FIELD})


def effective_client_expression():
    """The work item's own client, else its project's client, else NULL."""
    own = IssueClient.objects.filter(issue_id=OuterRef("pk")).values("client_id")[:1]
    of_project = ProjectClient.objects.filter(project_id=OuterRef("project_id")).values("client_id")[:1]
    return Coalesce(
        Subquery(own, output_field=UUIDField()),
        Subquery(of_project, output_field=UUIDField()),
        output_field=UUIDField(),
    )


def copy_by_expression():
    """Who made this copy, while "Annulla la copia" is still possible; NULL for every other task."""
    made = TaskCopy.objects.filter(
        issue_id=OuterRef("pk"), parent_copy__isnull=True, used_at__isnull=True
    ).values("created_by_id")[:1]
    return Subquery(made, output_field=UUIDField())


def publish_date_expression():
    day = TaskDate.objects.filter(issue_id=OuterRef("pk"), kind="pubblicazione").values("day")[:1]
    return Subquery(day, output_field=DateField())


def work_type_expression():
    kind = TaskType.objects.filter(issue_id=OuterRef("pk")).values("kind")[:1]
    return Subquery(kind, output_field=CharField())


def approval_due_expression():
    """The last day the client has to answer, while the task waits for it in its phase."""
    due = ClientApproval.objects.filter(
        issue_id=OuterRef("pk"), state_id=OuterRef("state_id"), status=ClientApproval.WAITING
    ).values("due_on")[:1]
    return Subquery(due, output_field=DateField())


def open_approval_expression(field, output_field):
    """A field of the client's approval that is ready to send or waits, in the task's phase."""
    rows = ClientApproval.objects.filter(
        issue_id=OuterRef("pk"),
        state_id=OuterRef("state_id"),
        status__in=(ClientApproval.READY, ClientApproval.WAITING),
    ).order_by("-created_at")
    return Subquery(rows.values(field)[:1], output_field=output_field)


def rounds_used_expression():
    """The full revision rounds the client asked (a micro fix does not count)."""
    rows = (
        ClientApproval.objects.filter(issue_id=OuterRef("pk"), status=ClientApproval.CHANGES, counts_round=True)
        .order_by()
        .values("issue_id")
        .annotate(rounds=Count("id"))
        .values("rounds")
    )
    return Coalesce(Subquery(rows, output_field=IntegerField()), Value(0))


def rounds_included_expression():
    """The rounds of the effective client's contract, else the usual two."""
    own = IssueClient.objects.filter(issue_id=OuterRef("pk")).values("client__included_revisions")[:1]
    of_project = ProjectClient.objects.filter(project_id=OuterRef("project_id")).values("client__included_revisions")[
        :1
    ]
    return Coalesce(
        Subquery(own, output_field=IntegerField()),
        Subquery(of_project, output_field=IntegerField()),
        Value(DEFAULT_ROUNDS),
    )


def review_open_expression():
    return Exists(
        InternalReview.objects.filter(issue_id=OuterRef("pk"), state_id=OuterRef("state_id"), closed_at__isnull=True)
    )


def seen_ids_expression():
    """The reviewers who marked "Visto" in the open internal review."""
    seen = ReviewSeen.objects.filter(review__issue_id=OuterRef("pk"), review__closed_at__isnull=True).order_by(
        "created_at"
    )
    return ArraySubquery(seen.values("reviewer_id"))


def _team(project):
    """The active members of the project named by the outer field `project`, never guests."""
    return ProjectMember.objects.filter(project_id=OuterRef(project), is_active=True, role__gte=TEAM_ROLE).values(
        "member_id"
    )


def reviewer_ids_expression():
    """Who has to look while an internal review is open, as reviews.task_reviewers says: the "Revisori" chosen on
    the task, otherwise the project's, only people of the team; with nobody, the responsible person (chosen on the
    task, otherwise the project's first Account). Without an open review, nobody."""
    people = ArrayField(UUIDField())
    chosen = TaskRole.objects.filter(issue_id=OuterRef("pk"), role=REVIEWER_ROLE)
    on_task = chosen.filter(member_id__in=Subquery(_team("issue__project_id")))
    in_project = ProjectRole.objects.filter(
        project_id=OuterRef("project_id"), role=REVIEWER_ROLE, member_id__in=Subquery(_team("project_id"))
    )
    # Two levels up: these two are read from inside the list of the one responsible person.
    responsible = Coalesce(
        Subquery(
            TaskRole.objects.filter(issue_id=OuterRef(OuterRef("pk")), role=RESPONSIBLE).values("member_id")[:1],
            output_field=UUIDField(),
        ),
        Subquery(
            ProjectRole.objects.filter(project_id=OuterRef(OuterRef("project_id")), role=RESPONSIBLE_ROLE)
            .order_by("created_at")
            .values("member_id")[:1],
            output_field=UUIDField(),
        ),
    )

    def only_responsible():
        return ArraySubquery(User.objects.filter(pk=responsible).values("id"))

    return Case(
        When(~review_open_expression(), then=Value([], output_field=people)),
        When(Exists(on_task), then=ArraySubquery(on_task.order_by("created_at").values("member_id"))),
        When(Exists(chosen), then=only_responsible()),
        When(Exists(in_project), then=ArraySubquery(in_project.order_by("created_at").values("member_id"))),
        default=only_responsible(),
        output_field=people,
    )


def choose_role_expression():
    """The role that who has the phase still has to choose on the task (project_templates.ROLE_CHOSEN_IN): the
    editor while a video is in "Girato" and nobody is chosen as its editor. NULL for every other task."""
    cases = []
    for phase, role in ROLE_CHOSEN_IN.items():
        in_phase = Exists(PhaseBinding.objects.filter(state_id=OuterRef("state_id"), phase=phase))
        chosen = Exists(TaskRole.objects.filter(issue_id=OuterRef("pk"), role=role))
        cases.append(When(in_phase & ~chosen, then=Value(role)))
    return Case(*cases, default=Value(None), output_field=CharField())


CARD_EXPRESSIONS = {
    APPROVAL_STATUS_FIELD: lambda: open_approval_expression("status", CharField()),
    APPROVAL_CONSENT_FIELD: lambda: open_approval_expression("consent", BooleanField()),
    ROUNDS_USED_FIELD: rounds_used_expression,
    ROUNDS_INCLUDED_FIELD: rounds_included_expression,
    REVIEW_OPEN_FIELD: review_open_expression,
    SEEN_FIELD: seen_ids_expression,
    REVIEWERS_FIELD: reviewer_ids_expression,
    CHOOSE_FIELD: choose_role_expression,
}


def annotate_atlante_fields(queryset):
    """Client, publication date, kind of work and what the board card needs, for each task, once."""
    missing = {}
    if CLIENT_FIELD not in queryset.query.annotations:
        missing[CLIENT_FIELD] = effective_client_expression()
    if PUBLISH_FIELD not in queryset.query.annotations:
        missing[PUBLISH_FIELD] = publish_date_expression()
    if COPY_FIELD not in queryset.query.annotations:
        missing[COPY_FIELD] = copy_by_expression()
    if WORK_TYPE_FIELD not in queryset.query.annotations:
        missing[WORK_TYPE_FIELD] = work_type_expression()
    if APPROVAL_FIELD not in queryset.query.annotations:
        missing[APPROVAL_FIELD] = approval_due_expression()
    for field, expression in CARD_EXPRESSIONS.items():
        if field not in queryset.query.annotations:
            missing[field] = expression()
    return queryset.annotate(**missing) if missing else queryset


def client_group_values(slug, project_id=None):
    """The groups shown when grouping by client, plus "None" for no client."""
    if project_id:
        ids = set(IssueClient.objects.filter(project_id=project_id).values_list("client_id", flat=True))
        ids |= set(ProjectClient.objects.filter(project_id=project_id).values_list("client_id", flat=True))
    else:
        ids = set(Client.objects.filter(workspace__slug=slug).values_list("id", flat=True))
    return list(ids) + ["None"]


# Ordering the table by client name: order_by=atlante_client__name (or with "-").
CLIENT_ORDER_KEYS = ("atlante_client__name", "-atlante_client__name")


def order_by_client(queryset, order_by_param):
    """Order by the effective client's name, items without client last.

    Returns the queryset and the key that Plane's paginator orders on, like
    Plane's own special orderings (priority, state)."""
    own = IssueClient.objects.filter(issue_id=OuterRef("pk")).values("client__name")[:1]
    of_project = ProjectClient.objects.filter(project_id=OuterRef("project_id")).values("client__name")[:1]
    queryset = queryset.annotate(
        atlante_client_name=Coalesce(
            Subquery(own, output_field=CharField()),
            Subquery(of_project, output_field=CharField()),
            output_field=CharField(),
        )
    )
    descending = order_by_param.startswith("-")
    name = F("atlante_client_name")
    queryset = queryset.order_by(name.desc(nulls_last=True) if descending else name.asc(nulls_last=True), "-created_at")
    return queryset, "-atlante_client_name" if descending else "atlante_client_name"
