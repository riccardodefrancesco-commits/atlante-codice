# Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Atlante's own tables. Plane's tables are never changed: we link to them.

- Client: the agency's client. Never deleted, only archived.
- ProjectClient: a project belongs to at most one client.
- IssueClient: a work item's own client, only in projects without a client
  (for example "Produzione video", where every item is for a different client).
- ProjectTemplate, PhaseBinding: the template a project follows and the phase
  role of each of its states (docs/specifica/08-fasi-dei-contenuti.md).
- ProjectRole, TaskRole, TaskDate, PhaseEntry: who does what in a project, the
  choices made on a single task, its dates and the log of its phases.
- TaskAssignment: since when the task has its executor, for the urgency days.
- TaskType: the kind of work of a task (video, copertina, post...).
- ClientApproval: every time a work waits for the client's OK (assaggio F, release 0.4).
- ClientMaterials: what the client still has to send for a task: the delivery days wait (release 0.4).
- RuleRun: every time an automatic rule did something on a task (assaggio C, release 0.4).
- InternalReview, ReviewSeen, Correction: the Revisioni section of a task (screen 10, release 0.4): every pass
  of the internal review with the "Visto" of the reviewers, and the corrections of the team and of the client.
- SectionState: how a person left a section of a task's sheet, opened or closed (screen 9, release 0.5).
- ClientImage: the logo and the symbol of a client (screen 4, release 0.5, compito 03 pezzo 6).
- PlaneCover: the photo Plane gave a project at random before piece 6, so the list of projects shows the client's
  logo instead of it.
- SferaView: a saved view of the Sfera di cristallo (compito 03, pezzo 9): one of Plane's workspace views, with what
  the Sfera adds to it (columns by phase, rows, quick filters, closed phases).

The effective client of a work item is its own client if set, otherwise the
client of its project, otherwise none.
"""

import uuid

from crum import get_current_user
from django.conf import settings
from django.db import models
from django.db.models import Q
from django.db.models.functions import Lower

from plane.db.models import BaseModel


class Client(BaseModel):
    workspace = models.ForeignKey("db.Workspace", on_delete=models.CASCADE, related_name="atlante_clients")
    name = models.CharField(max_length=255)
    code = models.CharField(max_length=12, help_text="Short code shown on cards, for example ALF")
    color = models.CharField(max_length=7, default="#3E63DD")
    internal_contact = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="atlante_followed_clients",
    )
    email = models.EmailField(blank=True, default="")
    website = models.URLField(blank=True, default="")
    internal_notes = models.TextField(blank=True, default="", help_text="Never shown to clients")
    # Revision rounds included in the client's contract (Condizioni Generali 3.0, article 8): the others are paid.
    included_revisions = models.PositiveSmallIntegerField(default=2)
    archived_at = models.DateTimeField(null=True, blank=True)
    external_source = models.CharField(max_length=255, null=True, blank=True)
    external_id = models.CharField(max_length=255, null=True, blank=True)

    class Meta:
        db_table = "atlante_client"
        ordering = ("name",)
        constraints = [
            models.UniqueConstraint(
                Lower("name"),
                "workspace",
                condition=Q(deleted_at__isnull=True),
                name="atlante_client_unique_name_per_workspace",
            ),
            models.UniqueConstraint(
                fields=["workspace", "code"],
                condition=Q(deleted_at__isnull=True),
                name="atlante_client_unique_code_per_workspace",
            ),
        ]

    def save(self, *args, **kwargs):
        self.name = self.name.strip()
        self.code = self.code.strip().upper()
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class AtlanteLinkModel(models.Model):
    """Link rows: no soft delete, so filters never pick up old links.

    Changing a client updates the link; the before and after go to the
    work item history.
    """

    id = models.UUIDField(default=uuid.uuid4, primary_key=True, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="+")
    updated_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="+")

    class Meta:
        abstract = True

    def save(self, *args, **kwargs):
        user = get_current_user()
        if user is not None and not user.is_anonymous:
            if self._state.adding:
                self.created_by = user
            else:
                self.updated_by = user
        super().save(*args, **kwargs)


class ProjectClient(AtlanteLinkModel):
    project = models.OneToOneField("db.Project", on_delete=models.CASCADE, related_name="atlante_client_link")
    client = models.ForeignKey(Client, on_delete=models.CASCADE, related_name="project_links")
    workspace = models.ForeignKey("db.Workspace", on_delete=models.CASCADE, related_name="+")

    class Meta:
        db_table = "atlante_project_client"


class IssueClient(AtlanteLinkModel):
    issue = models.OneToOneField("db.Issue", on_delete=models.CASCADE, related_name="atlante_client_link")
    client = models.ForeignKey(Client, on_delete=models.CASCADE, related_name="issue_links")
    project = models.ForeignKey("db.Project", on_delete=models.CASCADE, related_name="+")
    workspace = models.ForeignKey("db.Workspace", on_delete=models.CASCADE, related_name="+")

    class Meta:
        db_table = "atlante_issue_client"


class ProjectTemplate(AtlanteLinkModel):
    """The template a project follows, for example "video". One per project."""

    project = models.OneToOneField("db.Project", on_delete=models.CASCADE, related_name="atlante_template")
    template = models.CharField(max_length=40)

    class Meta:
        db_table = "atlante_project_template"


class PhaseBinding(AtlanteLinkModel):
    """The phase role of a state, for example "approvazione_cliente".

    Rules look at the role, never at the name, the color or the order of the
    state: admins rename, recolor and reorder states freely (Rick, 22 October).
    """

    state = models.OneToOneField("db.State", on_delete=models.CASCADE, related_name="atlante_phase")
    project = models.ForeignKey("db.Project", on_delete=models.CASCADE, related_name="+")
    template = models.CharField(max_length=40)
    phase = models.CharField(max_length=40)

    class Meta:
        db_table = "atlante_phase_binding"
        constraints = [
            models.UniqueConstraint(fields=["project", "phase"], name="atlante_phase_binding_one_state_per_phase")
        ]


class ProjectRoleQuerySet(models.QuerySet):
    def of_members(self):
        """Only the roles of people still active members of the team of the project: who is taken away from a
        project, or made a guest, gets nothing from the rows left (the Sfera, the Home of who coordinates or
        follows, the client images). The one place for it (security reviewer, fine 0.5, point 3)."""
        from plane.db.models import ProjectMember, WorkspaceMember

        return self.filter(
            # Still in the team of the workspace too: Plane takes people away from it changing the rows of the
            # projects in one go, without saving them one by one.
            models.Exists(
                WorkspaceMember.objects.filter(
                    workspace_id=models.OuterRef("project__workspace_id"),
                    member_id=models.OuterRef("member_id"),
                    is_active=True,
                    role__gte=15,
                )
            ),
            models.Exists(
                ProjectMember.objects.filter(
                    project_id=models.OuterRef("project_id"),
                    member_id=models.OuterRef("member_id"),
                    is_active=True,
                    # The team of the project: a person made a guest keeps no role (second security review).
                    role__gte=15,
                )
            )
        )


class ProjectRole(AtlanteLinkModel):
    """A person in a role of the project, for example Virginia as "editor". A role can have more people."""

    project = models.ForeignKey("db.Project", on_delete=models.CASCADE, related_name="atlante_roles")
    role = models.CharField(max_length=40)
    member = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")

    objects = ProjectRoleQuerySet.as_manager()

    class Meta:
        db_table = "atlante_project_role"
        constraints = [
            models.UniqueConstraint(fields=["project", "role", "member"], name="atlante_project_role_unique_member")
        ]


class TaskRole(AtlanteLinkModel):
    """A choice made on one task: its "responsabile", or people who replace the project's
    for a role (for example the editor picked by the lead videomaker)."""

    issue = models.ForeignKey("db.Issue", on_delete=models.CASCADE, related_name="atlante_roles")
    role = models.CharField(max_length=40)
    member = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")

    class Meta:
        db_table = "atlante_task_role"
        constraints = [
            models.UniqueConstraint(fields=["issue", "role", "member"], name="atlante_task_role_unique_member")
        ]


class TaskDate(AtlanteLinkModel):
    """A date of the task besides its deadline: "riprese" (shooting) or "pubblicazione"."""

    issue = models.ForeignKey("db.Issue", on_delete=models.CASCADE, related_name="atlante_dates")
    kind = models.CharField(max_length=40)
    day = models.DateField()

    class Meta:
        db_table = "atlante_task_date"
        constraints = [models.UniqueConstraint(fields=["issue", "kind"], name="atlante_task_date_one_per_kind")]


class PhaseEntry(AtlanteLinkModel):
    """Every time a task enters a phase: when, who moved it (created_by), the deadline and
    the people the rule chose. The base for time spent in each phase."""

    issue = models.ForeignKey("db.Issue", on_delete=models.CASCADE, related_name="atlante_phase_entries")
    state = models.ForeignKey("db.State", on_delete=models.SET_NULL, null=True, related_name="+")
    phase = models.CharField(max_length=40)
    deadline = models.DateField(null=True, blank=True)
    executor_ids = models.JSONField(default=list)
    rule = models.TextField(blank=True, default="")
    # How the task was just before this move (delivery, executors, open approvals and reviews, covers) and what the
    # rule left: "Annulla" puts it back exactly, without the rule of the phase (closing.py, pezzo 7).
    undo = models.JSONField(default=dict, blank=True)

    class Meta:
        db_table = "atlante_phase_entry"
        ordering = ("-created_at",)


class TaskAssignment(AtlanteLinkModel):
    """The urgency days start when someone is assigned (Rick, 22 October): the day the task got its
    executor (None while it has none) and the urgency its delivery date was counted with."""

    issue = models.OneToOneField("db.Issue", on_delete=models.CASCADE, related_name="atlante_assignment")
    assigned_on = models.DateField(null=True, blank=True)
    priority = models.CharField(max_length=30, blank=True, default="")

    class Meta:
        db_table = "atlante_task_assignment"


class TaskType(AtlanteLinkModel):
    """The kind of work of a task (project_templates.WORK_TYPES)."""

    issue = models.OneToOneField("db.Issue", on_delete=models.CASCADE, related_name="atlante_task_type")
    kind = models.CharField(max_length=30)

    class Meta:
        db_table = "atlante_task_type"


class ClientApproval(AtlanteLinkModel):
    """A work that waits for the client's OK (Condizioni Generali 3.0, articles 8 and 9.1). Until the portal
    (release 0.10) the 15 days start when someone in the team presses "Inviato al cliente" (sent_by), the
    day of sending does not count, and the silent consent is confirmed by a person (decided_by). The whole
    team of the project records the client's answer: decided_by is who recorded it."""

    READY, WAITING, APPROVED, AUTO_APPROVED, CHANGES, PASSED = (
        "da_inviare",
        "attesa",
        "approvata",
        "approvata_auto",
        "modifiche",
        "superata",
    )
    STATUSES = [
        (READY, READY),
        (WAITING, WAITING),
        (APPROVED, APPROVED),
        (AUTO_APPROVED, AUTO_APPROVED),
        (CHANGES, CHANGES),
        (PASSED, PASSED),
    ]

    issue = models.ForeignKey("db.Issue", on_delete=models.CASCADE, related_name="atlante_approvals")
    state = models.ForeignKey("db.State", on_delete=models.SET_NULL, null=True, related_name="+")
    phase = models.CharField(max_length=40)
    consent = models.BooleanField(default=False, help_text="An explicit yes is needed: no silent consent")
    sent_on = models.DateField(null=True, blank=True)
    sent_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="+")
    reminder_on = models.DateField(null=True, blank=True)
    due_on = models.DateField(null=True, blank=True, help_text="The client's last day, included")
    status = models.CharField(max_length=20, choices=STATUSES, default=READY)
    round = models.PositiveSmallIntegerField(default=1)
    counts_round = models.BooleanField(default=True, help_text="Changes asked: a full round (file _2), not a micro fix")
    note = models.TextField(blank=True, default="", help_text="What the client asked")
    decided_at = models.DateTimeField(null=True, blank=True)
    decided_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="+")
    next_state = models.ForeignKey("db.State", on_delete=models.SET_NULL, null=True, related_name="+")
    reminded_at = models.DateTimeField(null=True, blank=True)
    late_notice_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "atlante_client_approval"
        ordering = ("-created_at",)


class ClientMaterials(AtlanteLinkModel):
    """Materials or information the client still has to send for a task: texts, photos, accesses
    (Condizioni Generali 3.0, article 5.4). While they are missing the delivery days do not run; they
    start again the day the team marks them as arrived. One request is open at a time per task."""

    issue = models.ForeignKey("db.Issue", on_delete=models.CASCADE, related_name="atlante_materials")
    missing = models.TextField(help_text="What is missing, in the words of who asked: 'i testi e le foto'")
    requested_on = models.DateField()
    requested_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="+")
    arrived_on = models.DateField(null=True, blank=True)
    arrived_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="+")

    class Meta:
        db_table = "atlante_client_materials"
        ordering = ("-created_at",)
        constraints = [
            models.UniqueConstraint(
                fields=["issue"], condition=Q(arrived_on__isnull=True), name="atlante_one_open_materials_request"
            )
        ]


class RuleRun(AtlanteLinkModel):
    """What an automatic rule did, task by task (assaggio C): the register of the rules, and the guard that
    a rule never does the same thing twice (rules.py). `key` names the occasion, for example the
    delivery date a reminder was about: when the date changes the rule can speak again."""

    rule = models.CharField(max_length=40)
    issue = models.ForeignKey("db.Issue", on_delete=models.CASCADE, related_name="atlante_rule_runs")
    kind = models.CharField(max_length=40)
    key = models.CharField(max_length=40)
    day = models.DateField(help_text="The morning it ran")
    detail = models.TextField(blank=True, default="")

    class Meta:
        db_table = "atlante_rule_run"
        ordering = ("-created_at",)
        constraints = [models.UniqueConstraint(fields=["rule", "issue", "kind", "key"], name="atlante_rule_run_once")]


class InternalReview(AtlanteLinkModel):
    """A pass of the task in "Revisione interna" (screen 10, request 9): the reviewers mark "Visto", and who
    corrects starts when all of them have looked. Opened when the task enters the phase, closed when it leaves.
    `back_phase` is the phase the work came from: its people correct (the editor for a video)."""

    issue = models.ForeignKey("db.Issue", on_delete=models.CASCADE, related_name="atlante_reviews")
    state = models.ForeignKey("db.State", on_delete=models.SET_NULL, null=True, related_name="+")
    back_phase = models.CharField(max_length=40, blank=True, default="")
    opened_on = models.DateField()
    closed_at = models.DateTimeField(null=True, blank=True)
    all_seen_at = models.DateTimeField(null=True, blank=True, help_text="Everybody looked: the notice went")
    reviewer_ids = models.JSONField(default=list, help_text="Who had to look, kept when the review closes")

    class Meta:
        db_table = "atlante_internal_review"
        ordering = ("-created_at",)
        constraints = [
            models.UniqueConstraint(
                fields=["issue"], condition=Q(closed_at__isnull=True), name="atlante_one_open_review"
            )
        ]


class ReviewSeen(AtlanteLinkModel):
    """A reviewer has looked at the work of an internal review ("Visto"); created_at is when."""

    review = models.ForeignKey(InternalReview, on_delete=models.CASCADE, related_name="seen")
    reviewer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")

    class Meta:
        db_table = "atlante_review_seen"
        constraints = [models.UniqueConstraint(fields=["review", "reviewer"], name="atlante_review_seen_once")]


class Correction(AtlanteLinkModel):
    """One thing to correct, a row with a tick inside the task, never a task of its own: written by a reviewer
    in an internal review, or with the changes the client asked (a ClientApproval). The reference depends on
    the kind of work (the minute of a video, the slide, the page) and is optional; for posts and graphics an
    image with the marks is attached instead (one of the task's attachments)."""

    issue = models.ForeignKey("db.Issue", on_delete=models.CASCADE, related_name="atlante_corrections")
    review = models.ForeignKey(
        InternalReview, on_delete=models.CASCADE, null=True, blank=True, related_name="corrections"
    )
    approval = models.ForeignKey(
        ClientApproval, on_delete=models.CASCADE, null=True, blank=True, related_name="corrections"
    )
    text = models.TextField()
    reference = models.CharField(max_length=60, blank=True, default="")
    attachment = models.ForeignKey("db.FileAsset", on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    done_at = models.DateTimeField(null=True, blank=True)
    done_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="+")

    class Meta:
        db_table = "atlante_correction"
        ordering = ("created_at",)
        constraints = [
            models.CheckConstraint(
                condition=Q(review__isnull=False, approval__isnull=True)
                | Q(review__isnull=True, approval__isnull=False),
                name="atlante_correction_one_source",
            )
        ]


class SectionState(AtlanteLinkModel):
    """A section of a task's sheet opened or closed by hand (screen 9, release 0.5): Atlante remembers it for
    that person and that task, on every device. Without a row the section opens by itself when there is
    something for the person; something newer than the choice opens it again."""

    SECTIONS = ("descrizione", "revisioni", "commenti", "file", "sotto_task", "dettagli", "storico")
    CLOSED, OPEN = "chiusa", "aperta"

    issue = models.ForeignKey("db.Issue", on_delete=models.CASCADE, related_name="+")
    member = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    section = models.CharField(max_length=20)
    mode = models.CharField(max_length=10, choices=((CLOSED, "Chiusa"), (OPEN, "Aperta")))

    class Meta:
        db_table = "atlante_section_state"
        constraints = [
            models.UniqueConstraint(fields=["issue", "member", "section"], name="atlante_section_state_once")
        ]


class PartDone(AtlanteLinkModel):
    """A person finished their part of a task (compito 03, pezzo 2): the task left, going forward, a phase where
    they were the executor. "Fatte oggi" in the Home and "Fatte a <mese>" in Il tuo lavoro come from here, the
    same for a "ho finito", a "Passa a" in the sheet or a card dragged on the board."""

    issue = models.ForeignKey("db.Issue", on_delete=models.CASCADE, related_name="atlante_parts_done")
    member = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    phase = models.CharField(max_length=40)
    from_state = models.ForeignKey("db.State", on_delete=models.SET_NULL, null=True, related_name="+")
    to_state = models.ForeignKey("db.State", on_delete=models.SET_NULL, null=True, related_name="+")

    class Meta:
        db_table = "atlante_part_done"
        ordering = ("-created_at",)
        indexes = [models.Index(fields=["member", "created_at"], name="atlante_part_done_member_day")]


class ClientImage(AtlanteLinkModel):
    """The logo (horizontal, on the cards of the projects) or the symbol (square, on the small things) of a client
    (compito 03, pezzo 6; client_images.py). Small files kept in the database and read only through Atlante. Never
    deleted: a new image or "Togli" puts the old one aside."""

    LOGO, SYMBOL = "logo", "simbolo"

    client = models.ForeignKey(Client, on_delete=models.CASCADE, related_name="images")
    workspace = models.ForeignKey("db.Workspace", on_delete=models.CASCADE, related_name="+")
    kind = models.CharField(max_length=10, choices=((LOGO, "Logo"), (SYMBOL, "Simbolo")))
    content = models.BinaryField()
    content_type = models.CharField(max_length=40)
    removed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "atlante_client_image"
        ordering = ("-created_at",)
        constraints = [
            models.UniqueConstraint(
                fields=["client", "kind"], condition=Q(removed_at__isnull=True), name="atlante_client_image_one_in_use"
            )
        ]


class PlaneCover(AtlanteLinkModel):
    """The photo Plane put on a project at random, among its 29 stock photos, before piece 6 (from then on the Nuovo
    progetto window puts none). The list of projects shows the logo of the client instead of it; a photo somebody
    chooses later is different, so it shows."""

    project = models.OneToOneField("db.Project", on_delete=models.CASCADE, related_name="atlante_plane_cover")
    cover_image = models.TextField(blank=True, default="")
    cover_image_asset_id = models.UUIDField(null=True, blank=True)

    class Meta:
        db_table = "atlante_plane_cover"

    def matches(self, project):
        return (
            project.cover_image or ""
        ) == self.cover_image and project.cover_image_asset_id == self.cover_image_asset_id


class PersonPreference(AtlanteLinkModel):
    """The choices of a person that follow them on every device (compito 03, pezzo 7): "Festeggia con Faust",
    in the preferences of the profile. The new Profile of the 0.8 (docs/proposta-controllo.md) shows them in its
    own page. Without a row: the choices at the start."""

    ALWAYS, SPECIAL, NEVER = "sempre", "speciali", "mai"
    FAUST = ((ALWAYS, "Sempre"), (SPECIAL, "Nei momenti speciali"), (NEVER, "Mai"))

    member = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    faust = models.CharField(max_length=10, choices=FAUST, default=SPECIAL)

    class Meta:
        db_table = "atlante_person_preference"


class TaskCopy(AtlanteLinkModel):
    """A task made with "Duplica" (compito 03, pezzo 8): which task it is the copy of, and who made it (created_by)
    and when. "Annulla" of the notice and "Annulla la copia" of its menu take the copy away only for who made it,
    and only while nobody has worked on it. A sub-task copied together with its parent has `parent_copy`: it goes
    away with it."""

    issue = models.OneToOneField("db.Issue", on_delete=models.CASCADE, related_name="atlante_copy")
    source = models.ForeignKey("db.Issue", on_delete=models.SET_NULL, null=True, related_name="atlante_copies")
    parent_copy = models.ForeignKey("self", on_delete=models.CASCADE, null=True, blank=True, related_name="children")
    # Somebody has worked on the copy (a comment, another phase, a sub-task): from then on it is a task like the
    # others and "Annulla la copia" is no longer in its menu (Rick, 15 November).
    used_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "atlante_task_copy"


class SferaView(AtlanteLinkModel):
    """A saved view of the Sfera di cristallo (compito 03, pezzo 9; docs/proposta-bacheca-di-reparto.md): for example
    "Produzione video". It is one of Plane's views of the workspace (`view`: its name, Plane's "Filtri", who made it
    and whether only they see it), with what the Sfera adds in `settings`: how it opens (Bacheca, Elenco, Calendario,
    Tabella), the columns (moments or phases), the rows, the quick filters and the phases closed in the bar.
    Plane's own pages and addresses of the views never show a view that has this row (sfera_views.py)."""

    view = models.OneToOneField("db.IssueView", on_delete=models.CASCADE, related_name="atlante_sfera")
    workspace = models.ForeignKey("db.Workspace", on_delete=models.CASCADE, related_name="+")
    settings = models.JSONField(default=dict)

    class Meta:
        db_table = "atlante_sfera_view"


class WorkspaceLog(AtlanteLinkModel):
    """Who did what outside the tasks, which Plane does not record: clients (created, changed, archived, restored),
    the client of a project, the roles and the template of a project, the views of the Sfera taken away, a copy
    undone (security reviewer, fine 0.5, point 7; docs/regole/sicurezza.md, level 1, point 7). Only written, never
    changed: the screen that reads it comes with "Stato di Atlante" (0.8)."""

    workspace = models.ForeignKey("db.Workspace", on_delete=models.CASCADE, related_name="+")
    project = models.ForeignKey("db.Project", on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="+")
    action = models.CharField(max_length=60)
    detail = models.TextField(blank=True, default="")

    class Meta:
        db_table = "atlante_workspace_log"
        ordering = ("-created_at",)
