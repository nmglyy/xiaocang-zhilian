#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time: 2025-12-31
@File: stock_flow_model.py
@Desc: ERP库存流水跟踪 Model - 记录每次库存变动
"""
"""
ERP库存流水跟踪 Model
"""
from django.db import models
from decimal import Decimal

from common.fu_model import RootModel


class StockFlow(RootModel):
    """库存流水 - 记录每次库存变动"""

    BUSINESS_TYPE_CHOICES = [
        ('purchase_in', '采购入库'),
        ('purchase_return', '采购退货出库'),
        ('sales_out', '销售出库'),
        ('sales_return', '销售退货入库'),
        ('other_in', '其他入库'),
        ('other_out', '其他出库'),
        ('transfer_out', '调拨出库'),
        ('transfer_in', '调拨入库'),
        ('check_profit', '盘盈入库'),
        ('check_loss', '盘亏出库'),
    ]

    ORDER_TYPE_CHOICES = [
        ('purchase_in', '采购入库单'),
        ('purchase_return', '采购退货单'),
        ('sales_out', '销售出库单'),
        ('sales_return', '销售退货单'),
        ('other_in', '其他入库单'),
        ('other_out', '其他出库单'),
        ('transfer_order', '调拨单'),
        ('stock_check', '盘点单'),
    ]

    # 流水日期
    flow_date = models.DateTimeField(verbose_name='流水日期')

    # 关联信息
    warehouse = models.ForeignKey(
        to='core.Warehouse',
        on_delete=models.CASCADE,
        related_name='stock_flows',
        verbose_name='仓库'
    )
    goods = models.ForeignKey(
        to='core.Goods',
        on_delete=models.CASCADE,
        related_name='stock_flows',
        verbose_name='商品'
    )
    batch = models.ForeignKey(
        to='core.Batch',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='stock_flows',
        verbose_name='批次'
    )
    # S34：库位（可选，不指定则行为等价）
    location = models.ForeignKey(
        to='core.StorageLocation',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='stock_flows',
        verbose_name='库位'
    )

    # 业务信息
    business_type = models.CharField(
        max_length=20,
        choices=BUSINESS_TYPE_CHOICES,
        verbose_name='业务类型'
    )
    order_type = models.CharField(
        max_length=20,
        choices=ORDER_TYPE_CHOICES,
        verbose_name='单据类型'
    )
    order_id = models.CharField(max_length=36, verbose_name='单据ID')
    order_number = models.CharField(max_length=64, verbose_name='单据编号')

    # 数量信息
    before_quantity = models.DecimalField(default=0, max_digits=14, decimal_places=4, verbose_name='变动前数量')
    change_quantity = models.DecimalField(max_digits=14, decimal_places=4, verbose_name='变动数量（正数入库，负数出库）')
    after_quantity = models.DecimalField(max_digits=14, decimal_places=4, verbose_name='变动后数量')

    # 金额信息
    price = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
        verbose_name='单价'
    )
    amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0,
        verbose_name='金额'
    )

    # 红冲信息
    is_reversed = models.BooleanField(default=False, verbose_name='是否已红冲')
    reverse_flow = models.ForeignKey(
        'self',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='reverse_flows',
        verbose_name='红冲流水'
    )

    # 备注
    remark = models.CharField(
        max_length=512,
        null=True,
        blank=True,
        verbose_name='备注'
    )

    # S118/审计#05：跨系统幂等键。POS/外部系统重试同一请求时以此
    # 回放/拒重，不再依赖调用方的 meta 标记（进程崩溃会丢）。null 允许
    # （内部凭证式流水无键），唯一约束按 Postgres NULLS DISTINCT 生效。
    flow_key = models.CharField(
        max_length=64,
        null=True,
        blank=True,
        verbose_name='幂等键'
    )

    class Meta:
        db_table = "stock_flow"
        ordering = ("-flow_date", "-sys_create_datetime")
        verbose_name = "库存流水"
        verbose_name_plural = verbose_name
        constraints = [
            models.UniqueConstraint(
                fields=['flow_key'],
                condition=models.Q(flow_key__isnull=False),
                name='uniq_stock_flow_key',
            ),
        ]
        indexes = [
            models.Index(fields=['flow_date', 'warehouse']),
            models.Index(fields=['flow_date', 'goods']),
            models.Index(fields=['business_type']),
            models.Index(fields=['order_type', 'order_id']),
            models.Index(fields=['is_reversed']),
        ]

    def __str__(self):
        return f"{self.flow_date.strftime('%Y-%m-%d %H:%M')} - {self.goods.name} - {self.get_business_type_display()}"


class StockFlowSummary(RootModel):
    """库存流水汇总 - 用于库存台账"""

    warehouse = models.ForeignKey(
        to='core.Warehouse',
        on_delete=models.CASCADE,
        related_name='stock_summaries',
        verbose_name='仓库'
    )
    goods = models.ForeignKey(
        to='core.Goods',
        on_delete=models.CASCADE,
        related_name='stock_summaries',
        verbose_name='商品'
    )

    # 期初
    opening_quantity = models.DecimalField(default=0, max_digits=14, decimal_places=4, verbose_name='期初数量')
    opening_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0,
        verbose_name='期初金额'
    )

    # 本期入库
    period_in_quantity = models.DecimalField(default=0, max_digits=14, decimal_places=4, verbose_name='本期入库数量')
    period_in_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0,
        verbose_name='本期入库金额'
    )

    # 本期出库
    period_out_quantity = models.DecimalField(default=0, max_digits=14, decimal_places=4, verbose_name='本期出库数量')
    period_out_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0,
        verbose_name='本期出库金额'
    )

    # 期末
    closing_quantity = models.DecimalField(default=0, max_digits=14, decimal_places=4, verbose_name='期末数量')
    closing_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0,
        verbose_name='期末金额'
    )

    # 统计日期范围
    start_date = models.DateField(verbose_name='统计开始日期')
    end_date = models.DateField(verbose_name='统计结束日期')

    class Meta:
        db_table = "stock_flow_summary"
        verbose_name = "库存流水汇总"
        verbose_name_plural = verbose_name
        unique_together = [('warehouse', 'goods', 'start_date', 'end_date')]
        indexes = [
            models.Index(fields=['warehouse', 'start_date', 'end_date']),
            models.Index(fields=['goods', 'start_date', 'end_date']),
        ]
