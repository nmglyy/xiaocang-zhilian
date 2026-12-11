# P1-1: 企微企业客户标签缓存与本地映射

import uuid

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0036_wecom_material"),
    ]

    operations = [
        migrations.CreateModel(
            name="CrmWecomCorpTag",
            fields=[
                (
                    "id",
                    models.CharField(
                        default=uuid.uuid4,
                        editable=False,
                        help_text="主键ID",
                        max_length=36,
                        primary_key=True,
                        serialize=False,
                    ),
                ),
                (
                    "sys_create_datetime",
                    models.DateTimeField(auto_now_add=True, db_index=True, help_text="创建时间"),
                ),
                (
                    "sys_update_datetime",
                    models.DateTimeField(auto_now=True, db_index=True, help_text="更新时间"),
                ),
                (
                    "is_deleted",
                    models.BooleanField(db_index=True, default=False, help_text="是否删除（软删除标识）"),
                ),
                (
                    "remark",
                    models.CharField(blank=True, help_text="备注", max_length=256, null=True),
                ),
                (
                    "wecom_group_id",
                    models.CharField(db_index=True, max_length=64, verbose_name="企微标签组ID"),
                ),
                (
                    "wecom_group_name",
                    models.CharField(blank=True, default="", max_length=128, verbose_name="企微标签组名"),
                ),
                (
                    "wecom_tag_id",
                    models.CharField(
                        db_index=True, max_length=64, unique=True, verbose_name="企微标签ID"
                    ),
                ),
                ("wecom_tag_name", models.CharField(max_length=128, verbose_name="企微标签名")),
                (
                    "local_name",
                    models.CharField(
                        db_index=True,
                        help_text="写入 CRM profile.tags 的名称；默认等于企微标签名",
                        max_length=64,
                        verbose_name="本地标签名",
                    ),
                ),
                ("order", models.IntegerField(default=0, verbose_name="排序")),
                ("is_active", models.BooleanField(db_index=True, default=True, verbose_name="启用")),
                (
                    "last_synced_at",
                    models.DateTimeField(blank=True, null=True, verbose_name="最近拉取时间"),
                ),
                (
                    "sys_creator",
                    models.ForeignKey(
                        blank=True,
                        db_constraint=False,
                        help_text="创建人",
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="%(app_label)s_%(class)s_created",
                        to="core.user",
                    ),
                ),
                (
                    "sys_modifier",
                    models.ForeignKey(
                        blank=True,
                        db_constraint=False,
                        help_text="修改人",
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="%(app_label)s_%(class)s_modified",
                        to="core.user",
                    ),
                ),
            ],
            options={
                "verbose_name": "CRM企微企业标签",
                "verbose_name_plural": "CRM企微企业标签",
                "db_table": "crm_wecom_corp_tag",
                "ordering": ("wecom_group_name", "order", "local_name"),
            },
        ),
    ]
