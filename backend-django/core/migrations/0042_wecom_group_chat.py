# P2-1: 企微客户群缓存

import uuid

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0041_crm_assign_rule"),
    ]

    operations = [
        migrations.CreateModel(
            name="CrmWecomGroupChat",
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
                    "sort",
                    models.IntegerField(db_index=True, default=0, help_text="排序（数字越大越靠前）"),
                ),
                ("chat_id", models.CharField(db_index=True, max_length=64, unique=True, verbose_name="客户群ID")),
                ("name", models.CharField(blank=True, default="", max_length=128, verbose_name="群名")),
                (
                    "owner_userid",
                    models.CharField(blank=True, db_index=True, default="", max_length=64, verbose_name="群主userid"),
                ),
                ("notice", models.TextField(blank=True, default="", verbose_name="群公告")),
                ("member_count", models.PositiveIntegerField(default=0, verbose_name="成员数")),
                ("external_member_count", models.PositiveIntegerField(default=0, verbose_name="外部成员数")),
                ("create_time", models.DateTimeField(blank=True, null=True, verbose_name="群创建时间")),
                (
                    "status",
                    models.PositiveSmallIntegerField(
                        db_index=True,
                        default=0,
                        help_text="0正常 1离职待继承 2继承中 3继承完成",
                        verbose_name="跟进状态",
                    ),
                ),
                ("tags", models.JSONField(blank=True, default=list, verbose_name="本地群标签")),
                ("member_snapshot", models.JSONField(blank=True, default=list, verbose_name="成员快照")),
                ("last_synced_at", models.DateTimeField(blank=True, null=True, verbose_name="最近同步时间")),
                ("is_active", models.BooleanField(db_index=True, default=True, verbose_name="启用")),
                ("remark", models.CharField(blank=True, max_length=256, null=True, verbose_name="备注")),
                (
                    "sys_creator",
                    models.ForeignKey(
                        blank=True,
                        db_constraint=False,
                        help_text="创建人",
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="+",
                        to="core.user",
                        verbose_name="创建人",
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
                        related_name="+",
                        to="core.user",
                        verbose_name="修改人",
                    ),
                ),
            ],
            options={
                "verbose_name": "CRM企微客户群",
                "verbose_name_plural": "CRM企微客户群",
                "db_table": "crm_wecom_group_chat",
                "ordering": ("-last_synced_at", "-sys_create_datetime"),
            },
        ),
    ]
