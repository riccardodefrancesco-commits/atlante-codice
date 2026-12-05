# Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

import uuid

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


def mark_plane_covers(apps, schema_editor):
    """Until piece 6 the Nuovo progetto window gave every project a photo at random (Plane's getProjectFormValues):
    the photo each project has today is that one. Only marked, nothing is changed: a photo chosen later is different
    and shows in the list of projects."""
    Project = apps.get_model("db", "Project")
    PlaneCover = apps.get_model("atlante", "PlaneCover")
    for project in Project.objects.filter(deleted_at__isnull=True).only("id", "cover_image", "cover_image_asset_id"):
        if project.cover_image or project.cover_image_asset_id:
            PlaneCover.objects.get_or_create(
                project_id=project.id,
                defaults={
                    "cover_image": project.cover_image or "",
                    "cover_image_asset_id": project.cover_image_asset_id,
                },
            )


class Migration(migrations.Migration):
    dependencies = [
        ("atlante", "0018_avvisi_commento_con_nome"),
        ("db", "0125_reset_project_deploy_board_identity"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="ClientImage",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("kind", models.CharField(choices=[("logo", "Logo"), ("simbolo", "Simbolo")], max_length=10)),
                ("content", models.BinaryField()),
                ("content_type", models.CharField(max_length=40)),
                ("removed_at", models.DateTimeField(blank=True, null=True)),
                (
                    "client",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE, related_name="images", to="atlante.client"
                    ),
                ),
                (
                    "created_by",
                    models.ForeignKey(
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="+",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
                (
                    "updated_by",
                    models.ForeignKey(
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="+",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
                (
                    "workspace",
                    models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="+", to="db.workspace"),
                ),
            ],
            options={"db_table": "atlante_client_image", "ordering": ("-created_at",)},
        ),
        migrations.AddConstraint(
            model_name="clientimage",
            constraint=models.UniqueConstraint(
                condition=models.Q(("removed_at__isnull", True)),
                fields=("client", "kind"),
                name="atlante_client_image_one_in_use",
            ),
        ),
        migrations.CreateModel(
            name="PlaneCover",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("cover_image", models.TextField(blank=True, default="")),
                ("cover_image_asset_id", models.UUIDField(blank=True, null=True)),
                (
                    "created_by",
                    models.ForeignKey(
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="+",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
                (
                    "project",
                    models.OneToOneField(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="atlante_plane_cover",
                        to="db.project",
                    ),
                ),
                (
                    "updated_by",
                    models.ForeignKey(
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="+",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={"db_table": "atlante_plane_cover"},
        ),
        migrations.RunPython(mark_plane_covers, migrations.RunPython.noop),
    ]
