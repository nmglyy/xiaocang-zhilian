# Generated manually: finance sync subject map + push log

import uuid

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0033_workflow_approval_notify_log"),
    ]

    operations = [
        migrations.CreateModel(
            name="AccountSubjectMap",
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
                    models.BooleanField(db_index=True, default=False, help_text="是否软删除"),
                ),
                ("sort", models.IntegerField(default=0, help_text="排序", verbose_name="排序")),
                (
                    "target",
                    models.CharField(
                        choices=[("tplus", "畅捷通 T+"), ("k3cloud", "金蝶星空 K3Cloud")],
                        max_length=16,
                        verbose_name="目标系统",
                    ),
                ),
                ("remote_code", models.CharField(max_length=64, verbose_name="对方科目编码")),
                (
                    "local_subject",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="finance_sync_maps",
                        to="core.accountsubject",
                        verbose_name="本地科目",
                    ),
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
                "verbose_name": "财务科目映射",
                "verbose_name_plural": "财务科目映射",
                "db_table": "erp_account_subject_map",
                "ordering": ("target", "local_subject__code"),
            },
        ),
        migrations.CreateModel(
            name="FinanceSyncLog",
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
                    models.BooleanField(db_index=True, default=False, help_text="是否软删除"),
                ),
                ("sort", models.IntegerField(default=0, help_text="排序", verbose_name="排序")),
                (
                    "target",
                    models.CharField(
                        choices=[("tplus", "畅捷通 T+"), ("k3cloud", "金蝶星空 K3Cloud")],
                        db_index=True,
                        max_length=16,
                        verbose_name="目标系统",
                    ),
                ),
                (
                    "action",
                    models.CharField(
                        choices=[("create", "创建"), ("void", "作废")],
                        default="create",
                        max_length=16,
                        verbose_name="动作",
                    ),
                ),
                (
                    "status",
                    models.CharField(
                        choices=[
                            ("pending", "待推送"),
                            ("success", "成功"),
                            ("failed", "失败"),
                            ("skipped", "跳过"),
                        ],
                        db_index=True,
                        default="pending",
                        max_length=16,
                        verbose_name="状态",
                    ),
                ),
                (
                    "external_code",
                    models.CharField(blank=True, default="", max_length=50, verbose_name="外部编码"),
                ),
                (
                    "remote_id",
                    models.CharField(blank=True, default="", max_length=128, verbose_name="远端凭证ID"),
                ),
                ("request_payload", models.JSONField(blank=True, default=dict, verbose_name="请求体")),
                ("response_payload", models.JSONField(blank=True, default=dict, verbose_name="响应体")),
                (
                    "error_message",
                    models.CharField(blank=True, default="", max_length=512, verbose_name="错误信息"),
                ),
                ("retry_count", models.PositiveSmallIntegerField(default=0, verbose_name="重试次数")),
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
                (
                    "voucher",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="finance_sync_logs",
                        to="core.voucher",
                        verbose_name="本地凭证",
                    ),
                ),
            ],
            options={
                "verbose_name": "财务凭证同步日志",
                "verbose_name_plural": "财务凭证同步日志",
                "db_table": "erp_finance_sync_log",
                "ordering": ("-sys_create_datetime",),
            },
        ),
        migrations.AddConstraint(
            model_name="accountsubjectmap",
            constraint=models.UniqueConstraint(
                fields=("target", "local_subject"),
                name="uniq_subject_map_target_local",
            ),
        ),
        migrations.AddIndex(
            model_name="accountsubjectmap",
            index=models.Index(fields=["target", "remote_code"], name="erp_account_target_7a1e2d_idx"),
        ),
        migrations.AddConstraint(
            model_name="financesynclog",
            constraint=models.UniqueConstraint(
                fields=("voucher", "target", "action"),
                name="uniq_finance_sync_voucher_target_action",
            ),
        ),
        migrations.AddIndex(
            model_name="financesynclog",
            index=models.Index(fields=["status", "target"], name="erp_finance_status_3c4b1a_idx"),
        ),
        migrations.AddIndex(
            model_name="financesynclog",
            index=models.Index(fields=["external_code"], name="erp_finance_externa_8d2f0c_idx"),
        ),
    ]
