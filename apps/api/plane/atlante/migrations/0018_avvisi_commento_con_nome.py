# Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

import html

from django.db import migrations

from plane.atlante.notices import MENTION, TAGS, WORDS_LIMIT


def _name(user):
    full = f"{user.first_name} {user.last_name}".strip()
    return full or user.display_name or user.email


def _words(comment_html, names):
    text = str(comment_html or "")[:WORDS_LIMIT]
    text = MENTION.sub(lambda found: f" @{names[found.group(1)]} " if found.group(1) in names else " ", text)
    return " ".join(html.unescape(TAGS.sub(" ", text)).split())


def comment_notices_with_the_name(apps, schema_editor):
    """The notices "Commento" already written (second test of the pezzo 5, 4 November): to Alessandra, not mentioned,
    «Ciao controlli tu il montaggio?» becomes «Ciao @Virginia Prova controlli tu il montaggio?», as the new ones and as
    the mention to Virginia. Only the words of the notice, read again from its comment; nothing else.

    Careful, after the security reviewer: only when the comment is still there, in the task and project of the notice,
    and says what the notice says (an edited comment leaves the notice as it is); only for who is still an active
    member of the project; only the names of the active members of the workspace."""
    Notification = apps.get_model("db", "Notification")
    IssueComment = apps.get_model("db", "IssueComment")
    ProjectMember = apps.get_model("db", "ProjectMember")
    User = apps.get_model("db", "User")
    WorkspaceMember = apps.get_model("db", "WorkspaceMember")
    for notice in Notification.objects.filter(data__issue_activity__field="atlante_comment").iterator():
        activity = (notice.data or {}).get("issue_activity") or {}
        comment_id = activity.get("new_identifier")
        if not comment_id or not notice.project_id:
            continue
        comment_html = (
            IssueComment.objects.filter(
                pk=comment_id,
                deleted_at__isnull=True,
                issue_id=notice.entity_identifier,
                project_id=notice.project_id,
            )
            .values_list("comment_html", flat=True)
            .first()
        )
        ids = set(MENTION.findall(str(comment_html or "")[:WORDS_LIMIT]))
        if not ids:
            continue
        old = activity.get("issue_comment") or ""
        if " ".join(old.split()) != _words(comment_html, {}):
            continue
        if not ProjectMember.objects.filter(
            project_id=notice.project_id, member_id=notice.receiver_id, is_active=True
        ).exists():
            continue
        members = WorkspaceMember.objects.filter(
            workspace_id=notice.workspace_id, member_id__in=ids, is_active=True
        ).values_list("member_id", flat=True)
        names = {str(user.id): _name(user) for user in User.objects.filter(id__in=list(members))}
        words = _words(comment_html, names)
        if not words or words == old:
            continue
        activity.update({"issue_comment": words, "new_value": words[:200]})
        notice.data["issue_activity"] = activity
        Notification.objects.filter(pk=notice.pk).update(title=words, data=notice.data)


class Migration(migrations.Migration):
    dependencies = [("atlante", "0017_storico_senza_nome_doppio")]

    operations = [migrations.RunPython(comment_notices_with_the_name, migrations.RunPython.noop)]
