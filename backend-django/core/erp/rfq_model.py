# -*- coding: utf-8 -*-
"""S28：RFQ 询比价（供应商圈选 → 多家报价 → 加权比价 → 转采购订单）

域路线图 erp-domain-roadmap-2026-11.md §4.3。
前置：S27 供应商分级/合作状态（grade / coop_status）。
"""
from django.db import models

from common.fu_model import RootModel


class RfqOrder(RootModel):
    """询价单：draft → sent → quoted → closed；任意状态可 void。"""

    STATUS_CHOICES = [
        ('draft', '草稿'),
        ('sent', '已发出'),
        ('quoted', '已报价'),
        ('closed', '已关闭'),
        ('void', '已作废'),
    ]

    number = models.CharField(max_length=32, verbose_name='询价单号')
    name = models.CharField(max_length=128, null=True, blank=True, verbose_name='询价主题')
    order_date = models.DateField(verbose_name='询价日期')
    expected_date = models.DateField(null=True, blank=True, verbose_name='期望到货日')
    status = models.CharField(max_length=16, choices=STATUS_CHOICES, default='draft', verbose_name='状态')
    converted_po_number = models.CharField(max_length=64, null=True, blank=True, verbose_name='转单采购单号')
    remark = models.CharField(max_length=512, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = 'erp_rfq_order'
        ordering = ('-sys_create_datetime',)
        verbose_name = '询价单'
        verbose_name_plural = verbose_name

    @classmethod
    def get_number(cls):
        from core.erp.number_service import next_number
        return next_number(cls, 'RFQ001')


class RfqLine(RootModel):
    """询价物料行：一个物料可由多家供应商分别报价。"""

    rfq = models.ForeignKey(
        RfqOrder,
        on_delete=models.CASCADE,
        related_name='lines',
        verbose_name='询价单',
    )
    goods = models.ForeignKey(
        'core.Goods',
        on_delete=models.PROTECT,
        related_name='rfq_lines',
        verbose_name='物料',
    )
    unit = models.ForeignKey(
        'core.GoodsUnit',
        on_delete=models.PROTECT,
        related_name='rfq_lines',
        verbose_name='单位',
    )
    quantity = models.DecimalField(max_digits=14, decimal_places=4, verbose_name='数量')
    due_date = models.DateField(null=True, blank=True, verbose_name='需求交期')
    mrp_suggestion_id = models.CharField(max_length=36, null=True, blank=True, verbose_name='来源MRP建议ID')
    remark = models.CharField(max_length=256, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = 'erp_rfq_line'
        ordering = ('id',)
        verbose_name = '询价行'
        verbose_name_plural = verbose_name


class RfqQuoteLine(RootModel):
    """供应商报价行：同一行同一供应商重复报价时覆盖（服务层 upsert）。"""

    rfq = models.ForeignKey(
        RfqOrder,
        on_delete=models.CASCADE,
        related_name='quotes',
        verbose_name='询价单',
    )
    line = models.ForeignKey(
        RfqLine,
        on_delete=models.CASCADE,
        related_name='quotes',
        verbose_name='询价行',
    )
    supplier = models.ForeignKey(
        'core.Supplier',
        on_delete=models.PROTECT,
        related_name='rfq_quotes',
        verbose_name='供应商',
    )
    price = models.DecimalField(max_digits=12, decimal_places=2, verbose_name='含税单价')
    tax_rate = models.DecimalField(default=0, max_digits=8, decimal_places=2, verbose_name='税率(%)')
    lead_time_days = models.PositiveIntegerField(null=True, blank=True, verbose_name='交期(天)')
    selected = models.BooleanField(default=False, verbose_name='已选中')
    remark = models.CharField(max_length=256, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = 'erp_rfq_quote_line'
        ordering = ('line_id', 'price')
        verbose_name = '询价报价'
        verbose_name_plural = verbose_name
