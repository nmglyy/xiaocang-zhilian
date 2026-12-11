# C-23: CRM notify orchestration policy + log

import uuid

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0019_crm_wecom_contact_way"),
    ]

    operations = [
        migrations.CreateModel(
            name="CrmNotifyPolicy",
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
                ("intent", models.CharField(db_index=True, max_length=64, unique=True, verbose_name="意图编码")),
                ("name", models.CharField(max_length=128, verbose_name="策略名称")),
                (
                    "channel_priority",
                    models.JSONField(
                        blank=True,
                        default=list,
                        help_text='如 ["wechat","site","sms"]；V1 仅 site/wechat/sms',
                        verbose_name="通道优先级",
                    ),
                ),
                (
                    "fallback_until_success",
                    models.BooleanField(
                        default=True,
                        help_text="前一通道成功则不再发后续；失败则降级",
                        verbose_name="成功即停",
                    ),
                ),
                ("rate_limit_hours", models.PositiveIntegerField(default=1, verbose_name="频控小时")),
                (
                    "quiet_start",
                    models.IntegerField(
                        blank=True,
                        help_text="空=不启用",
                        null=True,
                        verbose_name="免打扰开始小时(0-23)",
                    ),
                ),
                ("quiet_end", models.IntegerField(blank=True, null=True, verbose_name="免打扰结束小时(0-23)")),
                (
                    "allow_in_quiet",
                    models.JSONField(
                        blank=True,
                        default=list,
                        help_text='默认 ["site"]',
                        verbose_name="免打扰仍允许通道",
                    ),
                ),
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
                "verbose_name": "CRM通知策略",
                "verbose_name_plural": "CRM通知策略",
                "db_table": "crm_notify_policy",
                "ordering": ("intent",),
            },
        ),
        migrations.CreateModel(
            name="CrmNotifyLog",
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
                ("intent", models.CharField(db_index=True, max_length=64, verbose_name="意图")),
                ("recipient_id", models.CharField(db_index=True, max_length=36, verbose_name="接收人")),
                ("title", models.CharField(max_length=256, verbose_name="标题")),
                ("content", models.TextField(blank=True, null=True, verbose_name="内容")),
                ("channels_tried", models.JSONField(blank=True, default=list, verbose_name="尝试通道")),
                ("channel_results", models.JSONField(blank=True, default=dict, verbose_name="通道结果")),
                ("success", models.BooleanField(db_index=True, default=False, verbose_name="是否成功")),
                ("skipped_reason", models.CharField(blank=True, max_length=128, null=True, verbose_name="跳过原因")),
                ("link_type", models.CharField(blank=True, max_length=64, null=True, verbose_name="关联类型")),
                ("link_id", models.CharField(blank=True, max_length=36, null=True, verbose_name="关联ID")),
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
                "verbose_name": "CRM通知日志",
                "verbose_name_plural": "CRM通知日志",
                "db_table": "crm_notify_log",
                "ordering": ("-sys_create_datetime",),
            },
        ),
        migrations.AddIndex(
            model_name="crmnotifylog",
            index=models.Index(fields=["intent", "recipient_id", "sys_create_datetime"], name="crm_notify__intent_7a2c1d_idx"),
        ),
    ]
