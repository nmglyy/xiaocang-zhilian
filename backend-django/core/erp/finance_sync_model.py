# -*- coding: utf-8 -*-
"""财务软件凭证外推：科目映射与推送日志"""
from django.db import models

from common.fu_model import RootModel
from core.erp.ledger_model import AccountSubject, Voucher


class AccountSubjectMap(RootModel):
    """本地会计科目 → 对方财务软件科目编码"""

    TARGET_TPLUS = "tplus"
    TARGET_K3CLOUD = "k3cloud"
    TARGET_CHOICES = [
        (TARGET_TPLUS, "畅捷通 T+"),
        (TARGET_K3CLOUD, "金蝶星空 K3Cloud"),
    ]

    local_subject = models.ForeignKey(
        AccountSubject,
        on_delete=models.CASCADE,
        related_name="finance_sync_maps",
        verbose_name="本地科目",
    )
    target = models.CharField(max_length=16, choices=TARGET_CHOICES, verbose_name="目标系统")
    remote_code = models.CharField(max_length=64, verbose_name="对方科目编码")

    class Meta:
        db_table = "erp_account_subject_map"
        verbose_name = "财务科目映射"
        verbose_name_plural = verbose_name
        ordering = ("target", "local_subject__code")
        constraints = [
            models.UniqueConstraint(
                fields=["target", "local_subject"],
                name="uniq_subject_map_target_local",
            ),
        ]
        indexes = [
            models.Index(fields=["target", "remote_code"]),
        ]

    def __str__(self):
        return f"{self.target}:{self.local_subject_id}->{self.remote_code}"


class FinanceSyncLog(RootModel):
    """凭证外推日志（出站）"""

    TARGET_TPLUS = AccountSubjectMap.TARGET_TPLUS
    TARGET_K3CLOUD = AccountSubjectMap.TARGET_K3CLOUD
    TARGET_CHOICES = AccountSubjectMap.TARGET_CHOICES

    ACTION_CREATE = "create"
    ACTION_VOID = "void"
    ACTION_CHOICES = [
        (ACTION_CREATE, "创建"),
        (ACTION_VOID, "作废"),
    ]

    STATUS_PENDING = "pending"
    STATUS_SUCCESS = "success"
    STATUS_FAILED = "failed"
    STATUS_SKIPPED = "skipped"
    STATUS_CHOICES = [
        (STATUS_PENDING, "待推送"),
        (STATUS_SUCCESS, "成功"),
        (STATUS_FAILED, "失败"),
        (STATUS_SKIPPED, "跳过"),
    ]

    voucher = models.ForeignKey(
        Voucher,
        on_delete=models.CASCADE,
        related_name="finance_sync_logs",
        verbose_name="本地凭证",
    )
    target = models.CharField(max_length=16, choices=TARGET_CHOICES, db_index=True, verbose_name="目标系统")
    action = models.CharField(max_length=16, choices=ACTION_CHOICES, default=ACTION_CREATE, verbose_name="动作")
    status = models.CharField(
        max_length=16, choices=STATUS_CHOICES, default=STATUS_PENDING, db_index=True, verbose_name="状态"
    )
    external_code = models.CharField(max_length=50, blank=True, default="", verbose_name="外部编码")
    remote_id = models.CharField(max_length=128, blank=True, default="", verbose_name="远端凭证ID")
    request_payload = models.JSONField(default=dict, blank=True, verbose_name="请求体")
    response_payload = models.JSONField(default=dict, blank=True, verbose_name="响应体")
    error_message = models.CharField(max_length=512, blank=True, default="", verbose_name="错误信息")
    retry_count = models.PositiveSmallIntegerField(default=0, verbose_name="重试次数")

    class Meta:
        db_table = "erp_finance_sync_log"
        verbose_name = "财务凭证同步日志"
        verbose_name_plural = verbose_name
        ordering = ("-sys_create_datetime",)
        constraints = [
            models.UniqueConstraint(
                fields=["voucher", "target", "action"],
                name="uniq_finance_sync_voucher_target_action",
            ),
        ]
        indexes = [
            models.Index(fields=["status", "target"]),
            models.Index(fields=["external_code"]),
        ]

    def __str__(self):
        return f"{self.target}/{self.action}/{self.status}/{self.voucher_id}"
