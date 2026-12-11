# Generated manually for AI assistant M1

import django.db.models.deletion
import uuid
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0024_crm_quote_contact_targets"),
    ]

    operations = [
        migrations.CreateModel(
            name="AiSession",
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
                (
                    "agent_key",
                    models.CharField(
                        choices=[
                            ("purchase", "采购异常助手"),
                            ("crm", "CRM 跟进助手"),
                            ("approval", "审批辅助助手"),
                        ],
                        db_index=True,
                        max_length=32,
                        verbose_name="助手类型",
                    ),
                ),
                ("title", models.CharField(blank=True, default="", max_length=128, verbose_name="标题")),
                (
                    "business_type",
                    models.CharField(blank=True, db_index=True, default="", max_length=64, verbose_name="业务类型"),
                ),
                (
                    "business_id",
                    models.CharField(blank=True, db_index=True, default="", max_length=36, verbose_name="业务ID"),
                ),
                (
                    "business_number",
                    models.CharField(blank=True, default="", max_length=64, verbose_name="业务单号"),
                ),
                ("context", models.JSONField(blank=True, default=dict, verbose_name="上下文")),
                ("status", models.CharField(db_index=True, default="active", max_length=16, verbose_name="状态")),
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
                    "user",
                    models.ForeignKey(
                        db_constraint=False,
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="ai_sessions",
                        to="core.user",
                        verbose_name="用户",
                    ),
                ),
            ],
            options={
                "verbose_name": "AI会话",
                "verbose_name_plural": "AI会话",
                "db_table": "ai_session",
                "ordering": ("-sys_create_datetime",),
            },
        ),
        migrations.CreateModel(
            name="AiMessage",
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
                (
                    "role",
                    models.CharField(
                        choices=[
                            ("user", "用户"),
                            ("assistant", "助手"),
                            ("system", "系统"),
                            ("tool", "工具"),
                        ],
                        max_length=16,
                        verbose_name="角色",
                    ),
                ),
                ("content", models.TextField(blank=True, default="", verbose_name="内容")),
                ("structured", models.JSONField(blank=True, default=dict, verbose_name="结构化结果")),
                ("tool_traces", models.JSONField(blank=True, default=list, verbose_name="工具轨迹")),
                ("usage", models.JSONField(blank=True, default=dict, verbose_name="用量")),
                (
                    "session",
                    models.ForeignKey(
                        db_constraint=False,
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="messages",
                        to="core.aisession",
                        verbose_name="会话",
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
                "verbose_name": "AI消息",
                "verbose_name_plural": "AI消息",
                "db_table": "ai_message",
                "ordering": ("sys_create_datetime",),
            },
        ),
        migrations.CreateModel(
            name="AiAuditLog",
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
                ("agent_key", models.CharField(db_index=True, max_length=32, verbose_name="助手类型")),
                ("action", models.CharField(default="message", max_length=64, verbose_name="动作")),
                ("business_type", models.CharField(blank=True, default="", max_length=64, verbose_name="业务类型")),
                ("business_id", models.CharField(blank=True, default="", max_length=36, verbose_name="业务ID")),
                ("tool_name", models.CharField(blank=True, default="", max_length=64, verbose_name="工具名")),
                (
                    "request_summary",
                    models.CharField(blank=True, default="", max_length=512, verbose_name="请求摘要"),
                ),
                ("success", models.BooleanField(default=True, verbose_name="是否成功")),
                ("latency_ms", models.IntegerField(default=0, verbose_name="耗时毫秒")),
                ("prompt_tokens", models.IntegerField(default=0, verbose_name="提示Token")),
                ("completion_tokens", models.IntegerField(default=0, verbose_name="补全Token")),
                (
                    "error_message",
                    models.CharField(blank=True, default="", max_length=512, verbose_name="错误信息"),
                ),
                ("extra", models.JSONField(blank=True, default=dict, verbose_name="扩展")),
                (
                    "session",
                    models.ForeignKey(
                        blank=True,
                        db_constraint=False,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="audit_logs",
                        to="core.aisession",
                        verbose_name="会话",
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
                (
                    "user",
                    models.ForeignKey(
                        blank=True,
                        db_constraint=False,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="ai_audit_logs",
                        to="core.user",
                        verbose_name="用户",
                    ),
                ),
            ],
            options={
                "verbose_name": "AI审计日志",
                "verbose_name_plural": "AI审计日志",
                "db_table": "ai_audit_log",
                "ordering": ("-sys_create_datetime",),
            },
        ),
        migrations.AddIndex(
            model_name="aisession",
            index=models.Index(fields=["user", "agent_key", "-sys_create_datetime"], name="ai_session_user_id_4f1a2c_idx"),
        ),
        migrations.AddIndex(
            model_name="aisession",
            index=models.Index(fields=["business_type", "business_id"], name="ai_session_busines_7c3d1e_idx"),
        ),
    ]
