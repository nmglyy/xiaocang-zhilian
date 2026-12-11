#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time: 2025-12-31
@File: sales_model.py
@Desc: ERP销售管理模块 Model - 销售订单、出库单、退货单等模型
"""
"""
ERP销售管理模块 Model
"""
from django.db import models
from decimal import Decimal
import re

from common.fu_model import RootModel


def _next_number(model_cls, default_number: str) -> str:
    if instance := model_cls.objects.order_by('-sys_create_datetime').first():
        if result := re.findall('[0-9]+', instance.number):
            current_number = result[-1]
            next_number = str(int(current_number) + 1)

            if len(current_number) > len(next_number):
                next_number = next_number.zfill(len(current_number))
        else:
            return default_number
    else:
        return default_number

    result = re.match(f'^(.*){current_number}(.*?)$', instance.number)
    prefix, suffix = result.group(1), result.group(2)
    return prefix + next_number + suffix


class SalesOrder(RootModel):
    """销售订单"""

    STATUS_CHOICES = [
        ('draft', '草稿'),
        ('pending', '待审核'),
        ('approved', '已审核'),
        ('processing', '处理中'),
        ('completed', '已完成'),
        ('cancelled', '已取消'),
    ]

    number = models.CharField(max_length=64, verbose_name='订单编号')
    client = models.ForeignKey(
        to='core.Client',
        on_delete=models.PROTECT,
        related_name='sales_orders',
        verbose_name='客户'
    )
    warehouse = models.ForeignKey(
        to='core.Warehouse',
        on_delete=models.PROTECT,
        related_name='sales_orders',
        verbose_name='出库仓库'
    )
    handler = models.CharField(max_length=64, null=True, blank=True, verbose_name='经手人')
    dept = models.ForeignKey(
        to='core.Dept',
        on_delete=models.SET_NULL,
        db_constraint=False,
        null=True,
        blank=True,
        related_name='sales_orders',
        verbose_name='销售部门',
    )
    project_id = models.CharField(max_length=36, null=True, blank=True, verbose_name='核算项目ID')
    project_name = models.CharField(max_length=128, null=True, blank=True, verbose_name='核算项目')
    contact = models.CharField(max_length=64, null=True, blank=True, verbose_name='联系人')
    phone = models.CharField(max_length=32, null=True, blank=True, verbose_name='联系电话')
    order_date = models.DateField(verbose_name='订单日期')
    delivery_date = models.DateField(null=True, blank=True, verbose_name='交货日期')
    total_amount = models.DecimalField(default=0, max_digits=12, decimal_places=2, verbose_name='订单总额')
    received_amount = models.DecimalField(default=0, max_digits=12, decimal_places=2, verbose_name='已收金额')
    status = models.CharField(max_length=16, choices=STATUS_CHOICES, default='draft', verbose_name='订单状态')
    parent_order = models.ForeignKey(
        'self',
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='child_orders',
        verbose_name='母单',
        help_text='S32：拆单产生的子单指向原单；原单减量继续履约',
    )
    remark = models.CharField(max_length=512, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = "sales_order"
        ordering = ("-order_date", "-sys_create_datetime")
        verbose_name = "销售订单"
        verbose_name_plural = verbose_name
        indexes = [
            models.Index(fields=['number', 'client']),
            models.Index(fields=['order_date', 'status']),
        ]

    def __str__(self):
        return f"{self.number} - {self.client.name}"

    @classmethod
    def get_number(cls):
        return _next_number(cls, 'SO001')


class SalesOrderItem(RootModel):
    """销售订单明细"""

    sales_order = models.ForeignKey(
        to='core.SalesOrder',
        on_delete=models.CASCADE,
        related_name='items',
        verbose_name='销售订单'
    )
    goods = models.ForeignKey(
        to='core.Goods',
        on_delete=models.PROTECT,
        related_name='sales_order_items',
        verbose_name='商品'
    )
    quantity = models.DecimalField(max_digits=14, decimal_places=4, verbose_name='数量')
    unit = models.ForeignKey(
        to='core.GoodsUnit',
        on_delete=models.PROTECT,
        related_name='sales_order_items',
        verbose_name='单位'
    )
    price = models.DecimalField(max_digits=12, decimal_places=2, verbose_name='单价')
    discount_rate = models.DecimalField(default=0, max_digits=8, decimal_places=2, verbose_name='折扣率(%)')
    discount_amount = models.DecimalField(default=0, max_digits=12, decimal_places=2, verbose_name='折扣金额')
    tax_rate = models.DecimalField(default=0, max_digits=8, decimal_places=2, verbose_name='税率(%)')
    tax_profile = models.ForeignKey(
        'core.TaxRate',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        db_constraint=False,
        related_name='+',
        verbose_name='税率档案',
    )
    tax_amount = models.DecimalField(default=0, max_digits=12, decimal_places=2, verbose_name='税额')
    total_amount = models.DecimalField(max_digits=12, decimal_places=2, verbose_name='金额')
    remark = models.CharField(max_length=512, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = "sales_order_item"
        verbose_name = "销售订单明细"
        verbose_name_plural = verbose_name


class SalesOut(RootModel):
    """销售出库单"""

    STATUS_CHOICES = [
        ('draft', '草稿'),
        ('pending', '待审核'),
        ('approved', '已审核'),
        ('completed', '已完成'),
        ('cancelled', '已取消'),
    ]

    number = models.CharField(max_length=64, verbose_name='出库单编号')
    sales_order = models.ForeignKey(
        to='core.SalesOrder',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='sales_outs',
        verbose_name='销售订单'
    )
    client = models.ForeignKey(
        to='core.Client',
        on_delete=models.PROTECT,
        related_name='sales_outs',
        verbose_name='客户'
    )
    warehouse = models.ForeignKey(
        to='core.Warehouse',
        on_delete=models.PROTECT,
        related_name='sales_outs',
        verbose_name='出库仓库'
    )
    dept = models.ForeignKey(
        to='core.Dept',
        on_delete=models.SET_NULL,
        db_constraint=False,
        null=True,
        blank=True,
        related_name='sales_outs',
        verbose_name='销售部门',
    )
    project_id = models.CharField(max_length=36, null=True, blank=True, verbose_name='核算项目ID')
    project_name = models.CharField(max_length=128, null=True, blank=True, verbose_name='核算项目')
    out_date = models.DateField(verbose_name='出库日期')
    total_amount = models.DecimalField(default=0, max_digits=12, decimal_places=2, verbose_name='出库总额')
    received_amount = models.DecimalField(default=0, max_digits=12, decimal_places=2, verbose_name='已收金额')
    status = models.CharField(max_length=16, choices=STATUS_CHOICES, default='draft', verbose_name='出库单状态')
    remark = models.CharField(max_length=512, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = "sales_out"
        ordering = ("-out_date", "-sys_create_datetime")
        verbose_name = "销售出库单"
        verbose_name_plural = verbose_name
        indexes = [
            models.Index(fields=['number', 'client']),
            models.Index(fields=['out_date', 'status']),
        ]

    def __str__(self):
        return f"{self.number} - {self.client.name}"

    @classmethod
    def get_number(cls):
        return _next_number(cls, 'SOUT001')


class SalesOutItem(RootModel):
    """销售出库单明细"""

    sales_out = models.ForeignKey(
        to='core.SalesOut',
        on_delete=models.CASCADE,
        related_name='items',
        verbose_name='销售出库单'
    )
    goods = models.ForeignKey(
        to='core.Goods',
        on_delete=models.PROTECT,
        related_name='sales_out_items',
        verbose_name='商品'
    )
    batch = models.ForeignKey(
        to='core.Batch',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='sales_out_items',
        verbose_name='批次'
    )
    quantity = models.DecimalField(max_digits=14, decimal_places=4, verbose_name='出库数量')
    unit = models.ForeignKey(
        to='core.GoodsUnit',
        on_delete=models.PROTECT,
        related_name='sales_out_items',
        verbose_name='单位'
    )
    price = models.DecimalField(max_digits=12, decimal_places=2, verbose_name='单价')
    discount_rate = models.DecimalField(default=0, max_digits=8, decimal_places=2, verbose_name='折扣率(%)')
    discount_amount = models.DecimalField(default=0, max_digits=12, decimal_places=2, verbose_name='折扣金额')
    tax_rate = models.DecimalField(default=0, max_digits=8, decimal_places=2, verbose_name='税率(%)')
    tax_profile = models.ForeignKey(
        'core.TaxRate',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        db_constraint=False,
        related_name='+',
        verbose_name='税率档案',
    )
    tax_amount = models.DecimalField(default=0, max_digits=12, decimal_places=2, verbose_name='税额')
    total_amount = models.DecimalField(max_digits=12, decimal_places=2, verbose_name='金额')
    cost_price = models.DecimalField(
        null=True,
        blank=True,
        max_digits=14,
        decimal_places=4,
        verbose_name='出库成本单价',
    )
    remark = models.CharField(max_length=512, null=True, blank=True, verbose_name='备注')
    sales_order_item = models.ForeignKey(
        to='core.SalesOrderItem',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='sales_out_items',
        verbose_name='销售订单明细',
    )

    class Meta:
        db_table = "sales_out_item"
        verbose_name = "销售出库单明细"
        verbose_name_plural = verbose_name


class SalesReturn(RootModel):
    """销售退货单"""

    STATUS_CHOICES = [
        ('draft', '草稿'),
        ('pending', '待审核'),
        ('approved', '已审核'),
        ('completed', '已完成'),
        ('cancelled', '已取消'),
    ]

    number = models.CharField(max_length=64, verbose_name='退货单编号')
    sales_out = models.ForeignKey(
        to='core.SalesOut',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='sales_returns',
        verbose_name='销售出库单'
    )
    client = models.ForeignKey(
        to='core.Client',
        on_delete=models.PROTECT,
        related_name='sales_returns',
        verbose_name='客户'
    )
    warehouse = models.ForeignKey(
        to='core.Warehouse',
        on_delete=models.PROTECT,
        related_name='sales_returns',
        verbose_name='入库仓库'
    )
    dept = models.ForeignKey(
        to='core.Dept',
        on_delete=models.SET_NULL,
        db_constraint=False,
        null=True,
        blank=True,
        related_name='sales_returns',
        verbose_name='销售部门',
    )
    project_id = models.CharField(max_length=36, null=True, blank=True, verbose_name='核算项目ID')
    project_name = models.CharField(max_length=128, null=True, blank=True, verbose_name='核算项目')
    return_date = models.DateField(verbose_name='退货日期')
    total_amount = models.DecimalField(default=0, max_digits=12, decimal_places=2, verbose_name='退货总额')
    refund_amount = models.DecimalField(default=0, max_digits=12, decimal_places=2, verbose_name='已退金额')
    status = models.CharField(max_length=16, choices=STATUS_CHOICES, default='draft', verbose_name='退货单状态')
    # S82：无来源退货须显式例外，避免静默脱离出库单
    orphan_allowed = models.BooleanField(default=False, verbose_name='允许无来源退货')
    orphan_reason = models.CharField(max_length=512, null=True, blank=True, verbose_name='无来源例外原因')
    remark = models.CharField(max_length=512, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = "sales_return"
        ordering = ("-return_date", "-sys_create_datetime")
        verbose_name = "销售退货单"
        verbose_name_plural = verbose_name
        indexes = [
            models.Index(fields=['number', 'client']),
            models.Index(fields=['return_date', 'status']),
        ]

    def __str__(self):
        return f"{self.number} - {self.client.name}"

    @classmethod
    def get_number(cls):
        return _next_number(cls, 'SRET001')


class SalesReturnItem(RootModel):
    """销售退货单明细"""

    sales_return = models.ForeignKey(
        to='core.SalesReturn',
        on_delete=models.CASCADE,
        related_name='items',
        verbose_name='销售退货单'
    )
    sales_out_item = models.ForeignKey(
        to='core.SalesOutItem',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='sales_return_items',
        verbose_name='来源出库明细',
    )
    goods = models.ForeignKey(
        to='core.Goods',
        on_delete=models.PROTECT,
        related_name='sales_return_items',
        verbose_name='商品'
    )
    batch = models.ForeignKey(
        to='core.Batch',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='sales_return_items',
        verbose_name='批次'
    )
    quantity = models.DecimalField(max_digits=14, decimal_places=4, verbose_name='退货数量')
    unit = models.ForeignKey(
        to='core.GoodsUnit',
        on_delete=models.PROTECT,
        related_name='sales_return_items',
        verbose_name='单位'
    )
    price = models.DecimalField(max_digits=12, decimal_places=2, verbose_name='单价')
    discount_rate = models.DecimalField(default=0, max_digits=8, decimal_places=2, verbose_name='折扣率(%)')
    discount_amount = models.DecimalField(default=0, max_digits=12, decimal_places=2, verbose_name='折扣金额')
    tax_rate = models.DecimalField(default=0, max_digits=8, decimal_places=2, verbose_name='税率(%)')
    tax_profile = models.ForeignKey(
        'core.TaxRate',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        db_constraint=False,
        related_name='+',
        verbose_name='税率档案',
    )
    tax_amount = models.DecimalField(default=0, max_digits=12, decimal_places=2, verbose_name='税额')
    total_amount = models.DecimalField(max_digits=12, decimal_places=2, verbose_name='金额')
    remark = models.CharField(max_length=512, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = "sales_return_item"
        verbose_name = "销售退货单明细"
        verbose_name_plural = verbose_name
