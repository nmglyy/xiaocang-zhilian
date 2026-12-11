#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""AI 会话 / 消息 / 审计模型（M1）。"""
from django.db import models

from common.fu_model import RootModel


class AiSession(RootModel):
    """业务助手会话。"""

    AGENT_CHOICES = [
        ("purchase", "采购异常助手"),
        ("crm", "CRM 跟进助手"),
        ("approval", "审批辅助助手"),
    ]

    agent_key = models.CharField(max_length=32, choices=AGENT_CHOICES, db_index=True, verbose_name="助手类型")
    user = models.ForeignKey(
        to="core.User",
        on_delete=models.CASCADE,
        related_name="ai_sessions",
        db_constraint=False,
        verbose_name="用户",
    )
    title = models.CharField(max_length=128, blank=True, default="", verbose_name="标题")
    business_type = models.CharField(max_length=64, blank=True, default="", db_index=True, verbose_name="业务类型")
    business_id = models.CharField(max_length=36, blank=True, default="", db_index=True, verbose_name="业务ID")
    business_number = models.CharField(max_length=64, blank=True, default="", verbose_name="业务单号")
    context = models.JSONField(default=dict, blank=True, verbose_name="上下文")
    status = models.CharField(max_length=16, default="active", db_index=True, verbose_name="状态")

    class Meta:
        db_table = "ai_session"
        ordering = ("-sys_create_datetime",)
        verbose_name = "AI会话"
        verbose_name_plural = verbose_name
        indexes = [
            models.Index(fields=["user", "agent_key", "-sys_create_datetime"]),
            models.Index(fields=["business_type", "business_id"]),
        ]


class AiMessage(RootModel):
    """会话消息。"""

    ROLE_CHOICES = [
        ("user", "用户"),
        ("assistant", "助手"),
        ("system", "系统"),
        ("tool", "工具"),
    ]

    session = models.ForeignKey(
        to="core.AiSession",
        on_delete=models.CASCADE,
        related_name="messages",
        db_constraint=False,
        verbose_name="会话",
    )
    role = models.CharField(max_length=16, choices=ROLE_CHOICES, verbose_name="角色")
    content = models.TextField(blank=True, default="", verbose_name="内容")
    structured = models.JSONField(default=dict, blank=True, verbose_name="结构化结果")
    tool_traces = models.JSONField(default=list, blank=True, verbose_name="工具轨迹")
    usage = models.JSONField(default=dict, blank=True, verbose_name="用量")

    class Meta:
        db_table = "ai_message"
        ordering = ("sys_create_datetime",)
        verbose_name = "AI消息"
        verbose_name_plural = verbose_name


class AiAuditLog(RootModel):
    """调用审计。"""

    user = models.ForeignKey(
        to="core.User",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="ai_audit_logs",
        db_constraint=False,
        verbose_name="用户",
    )
    session = models.ForeignKey(
        to="core.AiSession",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="audit_logs",
        db_constraint=False,
        verbose_name="会话",
    )
    agent_key = models.CharField(max_length=32, db_index=True, verbose_name="助手类型")
    action = models.CharField(max_length=64, default="message", verbose_name="动作")
    business_type = models.CharField(max_length=64, blank=True, default="", verbose_name="业务类型")
    business_id = models.CharField(max_length=36, blank=True, default="", verbose_name="业务ID")
    tool_name = models.CharField(max_length=64, blank=True, default="", verbose_name="工具名")
    request_summary = models.CharField(max_length=512, blank=True, default="", verbose_name="请求摘要")
    success = models.BooleanField(default=True, verbose_name="是否成功")
    latency_ms = models.IntegerField(default=0, verbose_name="耗时毫秒")
    prompt_tokens = models.IntegerField(default=0, verbose_name="提示Token")
    completion_tokens = models.IntegerField(default=0, verbose_name="补全Token")
    error_message = models.CharField(max_length=512, blank=True, default="", verbose_name="错误信息")
    extra = models.JSONField(default=dict, blank=True, verbose_name="扩展")

    class Meta:
        db_table = "ai_audit_log"
        ordering = ("-sys_create_datetime",)
        verbose_name = "AI审计日志"
        verbose_name_plural = verbose_name
