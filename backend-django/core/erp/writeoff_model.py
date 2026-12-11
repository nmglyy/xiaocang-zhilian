# -*- coding: utf-8 -*-
"""
往来核销（FIN-P1-01）

背景：原先收付款只把金额回写到业务单据的 paid_amount / received_amount，
没有独立的核销记录 —— 核销关系不可查、无法单笔反核销、也无法支持自动核销。

本模型记录「收款单/付款单」与「被核销单据」之间的勾对明细，
与业务单据上的已结金额保持同步（单据金额仍是余额口径的唯一来源）。
"""
from django.db import models

from common.fu_model import RootModel


class WriteOff(RootModel):
    """往来核销记录。"""

    DIRECTION_CHOICES = [
        ('receivable', '应收核销'),
        ('payable', '应付核销'),
    ]
    STATUS_CHOICES = [
        ('confirmed', '已核销'),
        ('reversed', '已反核销'),
    ]
    TARGET_CHOICES = [
        ('sales_out', '销售出库单'),
        ('sales_order', '销售订单'),
        ('purchase_in', '采购入库单'),
        ('purchase_order', '采购订单'),
        ('opening', '期初往来'),
    ]

    number = models.CharField(max_length=64, verbose_name='核销单号')
    direction = models.CharField(
        max_length=16, choices=DIRECTION_CHOICES, db_index=True, verbose_name='往来方向'
    )
    client = models.ForeignKey(
        'core.Client',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='writeoffs',
        verbose_name='客户',
    )
    supplier = models.ForeignKey(
        'core.Supplier',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='writeoffs',
        verbose_name='供应商',
    )
    writeoff_date = models.DateField(verbose_name='核销日期')
    amount = models.DecimalField(max_digits=16, decimal_places=2, verbose_name='核销金额')

    # 资金单据来源
    receipt = models.ForeignKey(
        'core.Receipt',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='writeoffs',
        verbose_name='收款单',
    )
    payment = models.ForeignKey(
        'core.Payment',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='writeoffs',
        verbose_name='付款单',
    )

    # 被核销对象
    target_type = models.CharField(
        max_length=32, choices=TARGET_CHOICES, verbose_name='被核销单据类型'
    )
    target_id = models.CharField(max_length=36, verbose_name='被核销单据ID')
    target_number = models.CharField(
        max_length=64, blank=True, default='', verbose_name='被核销单号'
    )

    status = models.CharField(
        max_length=16, choices=STATUS_CHOICES, default='confirmed', db_index=True, verbose_name='状态'
    )
    operator = models.CharField(max_length=64, blank=True, default='', verbose_name='核销人')
    reversed_at = models.DateTimeField(null=True, blank=True, verbose_name='反核销时间')
    remark = models.CharField(max_length=512, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = 'erp_writeoff'
        ordering = ('-writeoff_date', '-sys_create_datetime')
        verbose_name = '往来核销'
        verbose_name_plural = verbose_name
        indexes = [
            models.Index(fields=['direction', 'client'], name='erp_writeoff_dir_cli_idx'),
            models.Index(fields=['direction', 'supplier'], name='erp_writeoff_dir_sup_idx'),
            models.Index(fields=['target_type', 'target_id'], name='erp_writeoff_target_idx'),
            models.Index(fields=['receipt'], name='erp_writeoff_receipt_idx'),
            models.Index(fields=['payment'], name='erp_writeoff_payment_idx'),
        ]

    def __str__(self):
        return f'{self.number} {self.amount}'

    @classmethod
    def get_number(cls):
        from core.erp.number_service import next_number

        return next_number(cls, 'WO001')
