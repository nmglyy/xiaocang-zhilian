# P2-4: 企微群发任务

import uuid

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0044_wecom_group_sop"),
    ]

    operations = [
        migrations.CreateModel(
            name="CrmWecomMassTask",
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
                ("name", models.CharField(max_length=128, verbose_name="任务名称")),
                (
                    "chat_type",
                    models.CharField(
                        choices=[("single", "客户群发"), ("group", "客户群群发")],
                        db_index=True,
                        default="single",
                        max_length=16,
                        verbose_name="群发类型",
                    ),
                ),
                (
                    "sender_userid",
                    models.CharField(blank=True, default="", max_length=64, verbose_name="执行员工userid"),
                ),
                ("text", models.TextField(blank=True, default="", verbose_name="文本内容")),
                ("link_title", models.CharField(blank=True, default="", max_length=128, verbose_name="链接标题")),
                ("link_url", models.CharField(blank=True, default="", max_length=512, verbose_name="链接URL")),
                ("link_picurl", models.CharField(blank=True, default="", max_length=512, verbose_name="链接封面")),
                ("link_desc", models.CharField(blank=True, default="", max_length=256, verbose_name="链接描述")),
                ("external_userids", models.JSONField(blank=True, default=list, verbose_name="外部联系人列表")),
                ("chat_id_list", models.JSONField(blank=True, default=list, verbose_name="客户群ID列表")),
                (
                    "status",
                    models.CharField(
                        choices=[
                            ("draft", "草稿"),
                            ("submitted", "已提交"),
                            ("failed", "失败"),
                        ],
                        db_index=True,
                        default="draft",
                        max_length=16,
                        verbose_name="状态",
                    ),
                ),
                (
                    "msgid",
                    models.CharField(blank=True, db_index=True, default="", max_length=64, verbose_name="企微msgid"),
                ),
                ("fail_list", models.JSONField(blank=True, default=list, verbose_name="失败列表")),
                ("wecom_response", models.JSONField(blank=True, default=dict, verbose_name="企微响应")),
                ("error_message", models.CharField(blank=True, default="", max_length=512, verbose_name="错误信息")),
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
                "verbose_name": "CRM企微群发任务",
                "verbose_name_plural": "CRM企微群发任务",
                "db_table": "crm_wecom_mass_task",
                "ordering": ("-sys_create_datetime",),
            },
        ),
    ]
