# -*- coding: utf-8 -*-
"""
财务操作审计日志（FIN-P1-07）

背景：财务单据只留了 approved_by / posted_by / closed_by 这类"最后操作人"快照字段，
反结账、反记账、红字冲销等关键动作无法追溯（reopen_period 甚至只是覆盖式写 remark）。

本模型统一记录财务域的敏感操作，含操作前后快照、操作人与 IP。
只读追加，不提供修改接口。
"""
from django.db import models

from common.fu_model import RootModel


class FinanceAuditLog(RootModel):
    """财务操作审计日志。"""

    BIZ_CHOICES = [
        ('voucher', '记账凭证'),
        ('period', '会计期间'),
        ('opening', '期初余额'),
        ('writeoff', '往来核销'),
        ('fixed_asset', '固定资产'),
        ('expense_allocation', '费用分摊'),
    ]
    ACTION_CHOICES = [
        ('create', '新增'),
        ('update', '修改'),
        ('approve', '审核'),
        ('unapprove', '反审核'),
        ('post', '记账'),
        ('unpost', '反记账'),
        ('void', '作废'),
        ('reverse', '红字冲销'),
        ('close', '期末结账'),
        ('reopen', '反结账'),
        ('force_save', '强制保存'),
        ('depreciate', '计提折旧'),
        ('writeoff', '核销'),
        ('writeoff_reverse', '反核销'),
    ]

    biz_type = models.CharField(
        max_length=32, choices=BIZ_CHOICES, db_index=True, verbose_name='业务类型'
    )
    biz_id = models.CharField(max_length=36, blank=True, default='', verbose_name='业务对象ID')
    biz_number = models.CharField(
        max_length=64, blank=True, default='', verbose_name='业务单号'
    )
    action = models.CharField(
        max_length=32, choices=ACTION_CHOICES, db_index=True, verbose_name='操作'
    )

    book = models.ForeignKey(
        'core.AccountBook',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='finance_audit_logs',
        verbose_name='账套',
    )
    period_year = models.IntegerField(null=True, blank=True, db_index=True, verbose_name='会计年')
    period_month = models.IntegerField(null=True, blank=True, db_index=True, verbose_name='会计月')

    # 操作前后快照（仅保存关键字段，避免整表膨胀）
    snapshot_before = models.JSONField(null=True, blank=True, verbose_name='操作前')
    snapshot_after = models.JSONField(null=True, blank=True, verbose_name='操作后')

    operator_id = models.CharField(max_length=36, blank=True, default='', verbose_name='操作人ID')
    operator_name = models.CharField(
        max_length=64, blank=True, default='', db_index=True, verbose_name='操作人'
    )
    ip_address = models.CharField(max_length=64, blank=True, default='', verbose_name='IP')
    remark = models.CharField(max_length=512, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = 'erp_finance_audit_log'
        ordering = ('-sys_create_datetime',)
        verbose_name = '财务操作日志'
        verbose_name_plural = verbose_name
        indexes = [
            models.Index(fields=['biz_type', 'biz_id'], name='erp_finaud_biz_idx'),
            models.Index(fields=['action', 'period_year', 'period_month'], name='erp_finaud_act_idx'),
        ]

    def __str__(self):
        return f'{self.get_biz_type_display()} {self.get_action_display()} {self.biz_number}'

    @property
    def action_display(self) -> str:
        return self.get_action_display()

    @property
    def biz_type_display(self) -> str:
        return self.get_biz_type_display()
