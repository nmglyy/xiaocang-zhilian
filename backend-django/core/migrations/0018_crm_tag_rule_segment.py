# C-20: CRM tag rules + customer segments

import uuid

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0017_crm_ticket_warranty_parts"),
    ]

    operations = [
        migrations.CreateModel(
            name="CrmTagRule",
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
                ("sys_create_datetime", models.DateTimeField(auto_now_add=True, db_index=True, help_text="创建时间")),
                ("sys_update_datetime", models.DateTimeField(auto_now=True, db_index=True, help_text="更新时间")),
                ("is_deleted", models.BooleanField(db_index=True, default=False, help_text="是否删除（软删除标识）")),
                ("sort", models.IntegerField(db_index=True, default=0, help_text="排序（数字越大越靠前）")),
                ("code", models.CharField(db_index=True, max_length=64, unique=True, verbose_name="规则编码")),
                ("name", models.CharField(max_length=128, verbose_name="规则名称")),
                (
                    "rule_type",
                    models.CharField(
                        choices=[
                            ("dormant_days", "沉睡天数（无消费/无跟进）"),
                            ("min_orders", "累计订单数"),
                            ("min_consumption", "累计消费金额"),
                            ("avg_order", "客单价"),
                            ("stage", "生命周期等于"),
                            ("manual_only", "仅手工（占位）"),
                        ],
                        max_length=32,
                        verbose_name="规则类型",
                    ),
                ),
                ("tag", models.CharField(max_length=64, verbose_name="打上标签")),
                ("params", models.JSONField(blank=True, default=dict, verbose_name="参数")),
                (
                    "also_set_stage",
                    models.CharField(blank=True, max_length=32, null=True, verbose_name="同时设置生命周期"),
                ),
                ("remove_if_unmatched", models.BooleanField(default=False, verbose_name="不满足时移除标签")),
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
                "verbose_name": "CRM标签规则",
                "verbose_name_plural": "CRM标签规则",
                "db_table": "crm_tag_rule",
                "ordering": ("-sort", "sys_create_datetime"),
            },
        ),
        migrations.CreateModel(
            name="CrmSegment",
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
                ("sys_create_datetime", models.DateTimeField(auto_now_add=True, db_index=True, help_text="创建时间")),
                ("sys_update_datetime", models.DateTimeField(auto_now=True, db_index=True, help_text="更新时间")),
                ("is_deleted", models.BooleanField(db_index=True, default=False, help_text="是否删除（软删除标识）")),
                ("sort", models.IntegerField(db_index=True, default=0, help_text="排序（数字越大越靠前）")),
                ("name", models.CharField(max_length=128, verbose_name="分群名称")),
                ("code", models.CharField(db_index=True, max_length=64, unique=True, verbose_name="分群编码")),
                ("filters", models.JSONField(blank=True, default=dict, verbose_name="筛选条件")),
                ("is_active", models.BooleanField(db_index=True, default=True, verbose_name="启用")),
                ("remark", models.CharField(blank=True, max_length=256, null=True, verbose_name="备注")),
                ("last_run_at", models.DateTimeField(blank=True, null=True, verbose_name="最近预览/发券时间")),
                ("last_member_count", models.IntegerField(default=0, verbose_name="最近成员数")),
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
                "verbose_name": "CRM客户分群",
                "verbose_name_plural": "CRM客户分群",
                "db_table": "crm_segment",
                "ordering": ("-sys_create_datetime",),
            },
        ),
    ]
