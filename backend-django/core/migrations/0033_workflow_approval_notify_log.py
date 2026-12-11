# Generated manually: workflow approval IM notify log

import uuid

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0032_tax_invoice_attachment"),
    ]

    operations = [
        migrations.CreateModel(
            name="WorkflowApprovalNotifyLog",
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
                    models.DateTimeField(
                        auto_now_add=True, db_index=True, help_text="创建时间"
                    ),
                ),
                (
                    "sys_update_datetime",
                    models.DateTimeField(
                        auto_now=True, db_index=True, help_text="更新时间"
                    ),
                ),
                (
                    "is_deleted",
                    models.BooleanField(
                        db_index=True, default=False, help_text="是否软删除"
                    ),
                ),
                ("sort", models.IntegerField(default=0, help_text="排序", verbose_name="排序")),
                ("ticket_id", models.CharField(db_index=True, max_length=36, verbose_name="工单ID")),
                (
                    "approval_record_id",
                    models.CharField(
                        blank=True,
                        db_index=True,
                        default="",
                        max_length=36,
                        verbose_name="审批记录ID",
                    ),
                ),
                (
                    "business_type",
                    models.CharField(blank=True, default="", max_length=32, verbose_name="业务类型"),
                ),
                (
                    "business_id",
                    models.CharField(blank=True, default="", max_length=36, verbose_name="业务单据ID"),
                ),
                (
                    "business_number",
                    models.CharField(blank=True, default="", max_length=64, verbose_name="业务单号"),
                ),
                ("channel", models.CharField(db_index=True, max_length=16, verbose_name="渠道")),
                (
                    "recipient_user_id",
                    models.CharField(blank=True, default="", max_length=36, verbose_name="接收人用户ID"),
                ),
                (
                    "recipient_username",
                    models.CharField(blank=True, default="", max_length=64, verbose_name="接收人用户名"),
                ),
                (
                    "ext_userid",
                    models.CharField(blank=True, default="", max_length=128, verbose_name="外部用户ID"),
                ),
                ("title", models.CharField(blank=True, default="", max_length=256, verbose_name="标题")),
                ("summary", models.CharField(blank=True, default="", max_length=512, verbose_name="摘要")),
                (
                    "detail_url",
                    models.CharField(blank=True, default="", max_length=512, verbose_name="详情链接"),
                ),
                (
                    "status",
                    models.CharField(
                        db_index=True, default="pending", max_length=16, verbose_name="状态"
                    ),
                ),
                (
                    "error_message",
                    models.CharField(blank=True, default="", max_length=512, verbose_name="错误信息"),
                ),
                (
                    "provider_msg_id",
                    models.CharField(blank=True, default="", max_length=128, verbose_name="渠道消息ID"),
                ),
                (
                    "trigger",
                    models.CharField(default="batch_created", max_length=32, verbose_name="触发来源"),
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
                "verbose_name": "审批推送日志",
                "verbose_name_plural": "审批推送日志",
                "db_table": "workflow_approval_notify_log",
                "ordering": ["-sys_create_datetime"],
            },
        ),
        migrations.AddIndex(
            model_name="workflowapprovalnotifylog",
            index=models.Index(fields=["ticket_id", "channel"], name="workflow_ap_ticket__7b1c2a_idx"),
        ),
        migrations.AddIndex(
            model_name="workflowapprovalnotifylog",
            index=models.Index(
                fields=["approval_record_id", "channel", "trigger"],
                name="workflow_ap_approva_9c4e1d_idx",
            ),
        ),
    ]
