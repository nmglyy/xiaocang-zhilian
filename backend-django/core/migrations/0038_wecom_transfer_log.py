# P1-2 / P1-3: 企微在职/离职继承日志

import uuid

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0037_wecom_corp_tag"),
    ]

    operations = [
        migrations.CreateModel(
            name="CrmWecomTransferLog",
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
                    "transfer_kind",
                    models.CharField(
                        choices=[("on_job", "在职继承"), ("resigned", "离职继承")],
                        db_index=True,
                        default="on_job",
                        max_length=16,
                        verbose_name="继承类型",
                    ),
                ),
                (
                    "handover_userid",
                    models.CharField(db_index=True, max_length=64, verbose_name="原跟进员工userid"),
                ),
                (
                    "takeover_userid",
                    models.CharField(db_index=True, max_length=64, verbose_name="接替员工userid"),
                ),
                (
                    "external_userids",
                    models.JSONField(blank=True, default=list, verbose_name="外部联系人列表"),
                ),
                (
                    "profile_ids",
                    models.JSONField(blank=True, default=list, verbose_name="本地档案ID列表"),
                ),
                (
                    "transfer_success_msg",
                    models.CharField(
                        blank=True, default="", max_length=200, verbose_name="继承成功提示语"
                    ),
                ),
                (
                    "status",
                    models.CharField(
                        choices=[
                            ("submitted", "已提交"),
                            ("partial", "部分成功"),
                            ("failed", "失败"),
                        ],
                        db_index=True,
                        default="submitted",
                        max_length=16,
                        verbose_name="状态",
                    ),
                ),
                ("success_count", models.IntegerField(default=0, verbose_name="成功数")),
                ("fail_count", models.IntegerField(default=0, verbose_name="失败数")),
                (
                    "wecom_response",
                    models.JSONField(blank=True, default=dict, verbose_name="企微原始响应"),
                ),
                (
                    "result_detail",
                    models.JSONField(blank=True, default=dict, verbose_name="结果明细"),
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
                "verbose_name": "CRM企微继承日志",
                "verbose_name_plural": "CRM企微继承日志",
                "db_table": "crm_wecom_transfer_log",
                "ordering": ("-sys_create_datetime",),
            },
        ),
    ]
