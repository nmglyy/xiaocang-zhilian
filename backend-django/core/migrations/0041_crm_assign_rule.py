# P1-5: CRM 新客分配规则

import uuid

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0040_wecom_material_image"),
    ]

    operations = [
        migrations.CreateModel(
            name="CrmAssignRule",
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
                ("name", models.CharField(max_length=128, verbose_name="规则名称")),
                (
                    "priority",
                    models.PositiveIntegerField(
                        db_index=True,
                        default=100,
                        help_text="数字越小越先匹配",
                        verbose_name="优先级",
                    ),
                ),
                ("is_active", models.BooleanField(db_index=True, default=True, verbose_name="启用")),
                (
                    "match_source",
                    models.CharField(
                        blank=True,
                        default="",
                        help_text="空=不限；如 wecom",
                        max_length=32,
                        verbose_name="匹配来源",
                    ),
                ),
                (
                    "match_contact_way_code",
                    models.CharField(
                        blank=True,
                        db_index=True,
                        default="",
                        help_text="空=不限",
                        max_length=64,
                        verbose_name="匹配活码编码",
                    ),
                ),
                (
                    "match_lead_tag",
                    models.CharField(
                        blank=True,
                        default="",
                        help_text="空=不限；对应活码 lead_tag",
                        max_length=128,
                        verbose_name="匹配线索标签",
                    ),
                ),
                (
                    "strategy",
                    models.CharField(
                        choices=[
                            ("fixed", "指定负责人"),
                            ("round_robin", "成员轮询"),
                            ("to_public", "直接进公海"),
                        ],
                        db_index=True,
                        default="fixed",
                        max_length=32,
                        verbose_name="分配策略",
                    ),
                ),
                (
                    "assignee_user_ids",
                    models.JSONField(
                        blank=True,
                        default=list,
                        help_text="fixed 取第一个；round_robin 在列表内轮询",
                        verbose_name="负责人用户ID列表",
                    ),
                ),
                ("rr_cursor", models.PositiveIntegerField(default=0, verbose_name="轮询游标")),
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
                "verbose_name": "CRM分配规则",
                "verbose_name_plural": "CRM分配规则",
                "db_table": "crm_assign_rule",
                "ordering": ("priority", "sys_create_datetime"),
            },
        ),
    ]
