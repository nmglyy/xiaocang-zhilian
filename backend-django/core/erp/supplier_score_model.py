# -*- coding: utf-8 -*-
"""S29：供应商绩效月快照（准时率 / 来料合格率 / 退货率）

数据源全部复用既有表，不新增采集点：
- 准时率：PurchaseIn.in_date vs PurchaseOrder.delivery_date
- 合格率：QcOrder(qc_type='iqc').pass_qty / (pass_qty + fail_qty)
- 退货率：PurchaseReturnItem.quantity / PurchaseInItem.quantity（同月）
"""
from django.db import models

from common.fu_model import RootModel


class SupplierScoreCard(RootModel):
    """供应商月度绩效快照：同期重复计算覆盖（服务层 upsert）。"""

    GRADE_SUGGEST_CHOICES = [
        ('A', 'A 级'),
        ('B', 'B 级'),
        ('C', 'C 级'),
        ('D', 'D 级'),
    ]

    supplier = models.ForeignKey(
        'core.Supplier',
        on_delete=models.CASCADE,
        related_name='score_cards',
        verbose_name='供应商',
    )
    period_start = models.DateField(verbose_name='周期起')
    period_end = models.DateField(verbose_name='周期止')

    # 准时率
    receipt_count = models.PositiveIntegerField(default=0, verbose_name='入库单数')
    on_time_count = models.PositiveIntegerField(default=0, verbose_name='准时单数')
    on_time_rate = models.DecimalField(
        default=0, max_digits=6, decimal_places=2, verbose_name='准时率(%)'
    )
    # 来料合格率
    iqc_qty = models.DecimalField(
        default=0, max_digits=16, decimal_places=4, verbose_name='来料检验数量'
    )
    iqc_pass_qty = models.DecimalField(
        default=0, max_digits=16, decimal_places=4, verbose_name='来料合格数量'
    )
    qualified_rate = models.DecimalField(
        default=0, max_digits=6, decimal_places=2, verbose_name='来料合格率(%)'
    )
    # 退货率
    receive_qty = models.DecimalField(
        default=0, max_digits=16, decimal_places=4, verbose_name='入库数量'
    )
    return_qty = models.DecimalField(
        default=0, max_digits=16, decimal_places=4, verbose_name='退货数量'
    )
    return_rate = models.DecimalField(
        default=0, max_digits=6, decimal_places=2, verbose_name='退货率(%)'
    )

    score = models.DecimalField(
        default=0, max_digits=6, decimal_places=2, db_index=True, verbose_name='综合得分'
    )
    suggested_grade = models.CharField(
        max_length=8,
        choices=GRADE_SUGGEST_CHOICES,
        null=True,
        blank=True,
        verbose_name='建议等级',
    )
    detail = models.JSONField(
        default=dict,
        blank=True,
        verbose_name='明细单据',
        help_text='可追溯单据号：{late_receipts, reject_iqc, returns}',
    )
    computed_at = models.DateTimeField(null=True, blank=True, verbose_name='计算时间')

    class Meta:
        db_table = 'erp_supplier_score_card'
        ordering = ('-period_start', '-score')
        verbose_name = '供应商绩效'
        verbose_name_plural = verbose_name
        indexes = [
            models.Index(fields=['supplier', 'period_start']),
            models.Index(fields=['period_start', 'score']),
        ]
