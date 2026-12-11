#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time: 2025-12-31
@File: purchase_model.py
@Desc: ERP采购管理模块 Model - 采购订单、入库单、退货单等模型
"""
"""
ERP采购管理模块 Model
"""
from django.db import models
from decimal import Decimal
import re
from common.fu_model import RootModel


class PurchaseOrder(RootModel):
    """采购订单"""

    STATUS_CHOICES = [
        ('draft', '草稿'),
        ('pending', '待审核'),
        ('approved', '已审核'),
        ('processing', '处理中'),
        ('completed', '已完成'),
        ('cancelled', '已取消'),
    ]

    number = models.CharField(max_length=64, verbose_name='订单编号')
    supplier = models.ForeignKey(
        to='core.Supplier',
        on_delete=models.PROTECT,
        related_name='purchase_orders',
        verbose_name='供应商'
    )
    warehouse = models.ForeignKey(
        to='core.Warehouse',
        on_delete=models.PROTECT,
        related_name='purchase_orders',
        verbose_name='入库仓库'
    )
    handler = models.CharField(max_length=64, null=True, blank=True, verbose_name='经手人')
    dept = models.ForeignKey(
        to='core.Dept',
        on_delete=models.SET_NULL,
        db_constraint=False,
        null=True,
        blank=True,
        related_name='purchase_orders',
        verbose_name='采购部门',
    )
    project_id = models.CharField(max_length=36, null=True, blank=True, verbose_name='核算项目ID')
    project_name = models.CharField(max_length=128, null=True, blank=True, verbose_name='核算项目')
    handle_time = models.DateField(null=True, blank=True, verbose_name='处理时间')
    contact = models.CharField(max_length=64, null=True, blank=True, verbose_name='联系人')
    phone = models.CharField(max_length=32, null=True, blank=True, verbose_name='联系电话')
    order_date = models.DateField(verbose_name='订单日期')
    delivery_date = models.DateField(null=True, blank=True, verbose_name='交货日期')
    other_amount = models.DecimalField(default=0, max_digits=12, decimal_places=2, verbose_name='其他费用')
    total_amount = models.DecimalField(default=0, max_digits=12, decimal_places=2, verbose_name='订单总额')
    paid_amount = models.DecimalField(default=0, max_digits=12, decimal_places=2, verbose_name='已付金额')
    status = models.CharField(max_length=16, choices=STATUS_CHOICES, default='draft', verbose_name='订单状态')
    # S71：供应商门户确认（不改主状态机）
    SUPPLIER_ACK_CHOICES = [
        ('none', '待确认'),
        ('confirmed', '已确认'),
        ('rejected', '已拒绝'),
    ]
    supplier_ack_status = models.CharField(
        max_length=16,
        choices=SUPPLIER_ACK_CHOICES,
        default='none',
        verbose_name='供应商确认状态',
    )
    supplier_ack_at = models.DateTimeField(null=True, blank=True, verbose_name='供应商确认时间')
    supplier_ack_remark = models.CharField(
        max_length=512, null=True, blank=True, verbose_name='供应商确认备注'
    )
    remark = models.CharField(max_length=512, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = "purchase_order"
        ordering = ("-order_date", "-sys_create_datetime")
        verbose_name = "采购订单"
        verbose_name_plural = verbose_name
        indexes = [
            models.Index(fields=['number', 'supplier']),
            models.Index(fields=['order_date', 'status']),
        ]

    def __str__(self):
        return f"{self.number} - {self.supplier.name}"

    @classmethod
    def get_number(cls):
        default_number = 'PO001'
        if instance := cls.objects.order_by('-sys_create_datetime').first():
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


class PurchaseOrderItem(RootModel):
    """采购订单明细"""

    purchase_order = models.ForeignKey(
        to='core.PurchaseOrder',
        on_delete=models.CASCADE,
        related_name='items',
        verbose_name='采购订单'
    )
    goods = models.ForeignKey(
        to='core.Goods',
        on_delete=models.PROTECT,
        related_name='purchase_order_items',
        verbose_name='商品'
    )
    quantity = models.DecimalField(max_digits=14, decimal_places=4, verbose_name='数量')
    unit = models.ForeignKey(
        to='core.GoodsUnit',
        on_delete=models.PROTECT,
        related_name='purchase_order_items',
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
        db_table = "purchase_order_item"
        verbose_name = "采购订单明细"
        verbose_name_plural = verbose_name


class PurchaseIn(RootModel):
    """采购入库单"""

    STATUS_CHOICES = [
        ('draft', '草稿'),
        ('pending', '待审核'),
        ('approved', '已审核'),
        ('completed', '已完成'),
        ('cancelled', '已取消'),
    ]

    number = models.CharField(max_length=64, verbose_name='入库单编号')
    purchase_order = models.ForeignKey(
        to='core.PurchaseOrder',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='purchase_ins',
        verbose_name='采购订单'
    )
    supplier = models.ForeignKey(
        to='core.Supplier',
        on_delete=models.PROTECT,
        related_name='purchase_ins',
        verbose_name='供应商'
    )
    warehouse = models.ForeignKey(
        to='core.Warehouse',
        on_delete=models.PROTECT,
        related_name='purchase_ins',
        verbose_name='入库仓库'
    )
    in_date = models.DateField(verbose_name='入库日期')
    dept = models.ForeignKey(
        to='core.Dept',
        on_delete=models.SET_NULL,
        db_constraint=False,
        null=True,
        blank=True,
        related_name='purchase_ins',
        verbose_name='采购部门',
    )
    project_id = models.CharField(max_length=36, null=True, blank=True, verbose_name='核算项目ID')
    project_name = models.CharField(max_length=128, null=True, blank=True, verbose_name='核算项目')
    total_amount = models.DecimalField(default=0, max_digits=12, decimal_places=2, verbose_name='入库总额')
    paid_amount = models.DecimalField(default=0, max_digits=12, decimal_places=2, verbose_name='已付金额')
    status = models.CharField(max_length=16, choices=STATUS_CHOICES, default='draft', verbose_name='入库单状态')
    remark = models.CharField(max_length=512, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = "purchase_in"
        ordering = ("-in_date", "-sys_create_datetime")
        verbose_name = "采购入库单"
        verbose_name_plural = verbose_name
        indexes = [
            models.Index(fields=['number', 'supplier']),
            models.Index(fields=['in_date', 'status']),
        ]

    def __str__(self):
        return f"{self.number} - {self.supplier.name}"

    @classmethod
    def get_number(cls):
        default_number = 'IN001'
        if instance := cls.objects.order_by('-sys_create_datetime').first():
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


class PurchaseInItem(RootModel):
    """采购入库单明细"""

    purchase_in = models.ForeignKey(
        to='core.PurchaseIn',
        on_delete=models.CASCADE,
        related_name='items',
        verbose_name='采购入库单'
    )
    goods = models.ForeignKey(
        to='core.Goods',
        on_delete=models.PROTECT,
        related_name='purchase_in_items',
        verbose_name='商品'
    )
    batch = models.ForeignKey(
        to='core.Batch',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='purchase_in_items',
        verbose_name='批次'
    )
    batch_number = models.CharField(max_length=64, null=True, blank=True, verbose_name='批次号')
    supplier_batch_no = models.CharField(max_length=64, null=True, blank=True, verbose_name='供应商批次号')
    production_date = models.DateField(null=True, blank=True, verbose_name='生产日期')
    expiration_date = models.DateField(null=True, blank=True, verbose_name='到期日期')
    quantity = models.DecimalField(max_digits=14, decimal_places=4, verbose_name='入库数量')
    unit = models.ForeignKey(
        to='core.GoodsUnit',
        on_delete=models.PROTECT,
        related_name='purchase_in_items',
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
    purchase_order_item = models.ForeignKey(
        to='core.PurchaseOrderItem',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='purchase_in_items',
        verbose_name='采购订单明细',
    )

    class Meta:
        db_table = "purchase_in_item"
        verbose_name = "采购入库单明细"
        verbose_name_plural = verbose_name


class PurchaseReturn(RootModel):
    """采购退货单"""

    STATUS_CHOICES = [
        ('draft', '草稿'),
        ('pending', '待审核'),
        ('approved', '已审核'),
        ('completed', '已完成'),
        ('cancelled', '已取消'),
    ]

    number = models.CharField(max_length=64, verbose_name='退货单编号')
    purchase_in = models.ForeignKey(
        to='core.PurchaseIn',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='purchase_returns',
        verbose_name='采购入库单'
    )
    supplier = models.ForeignKey(
        to='core.Supplier',
        on_delete=models.PROTECT,
        related_name='purchase_returns',
        verbose_name='供应商'
    )
    warehouse = models.ForeignKey(
        to='core.Warehouse',
        on_delete=models.PROTECT,
        related_name='purchase_returns',
        verbose_name='出库仓库'
    )
    return_date = models.DateField(verbose_name='退货日期')
    dept = models.ForeignKey(
        to='core.Dept',
        on_delete=models.SET_NULL,
        db_constraint=False,
        null=True,
        blank=True,
        related_name='purchase_returns',
        verbose_name='采购部门',
    )
    project_id = models.CharField(max_length=36, null=True, blank=True, verbose_name='核算项目ID')
    project_name = models.CharField(max_length=128, null=True, blank=True, verbose_name='核算项目')
    total_amount = models.DecimalField(default=0, max_digits=12, decimal_places=2, verbose_name='退货总额')
    refund_amount = models.DecimalField(default=0, max_digits=12, decimal_places=2, verbose_name='已退金额')
    status = models.CharField(max_length=16, choices=STATUS_CHOICES, default='draft', verbose_name='退货单状态')
    # S82：无来源退货须显式例外
    orphan_allowed = models.BooleanField(default=False, verbose_name='允许无来源退货')
    orphan_reason = models.CharField(max_length=512, null=True, blank=True, verbose_name='无来源例外原因')
    remark = models.CharField(max_length=512, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = "purchase_return"
        ordering = ("-return_date", "-sys_create_datetime")
        verbose_name = "采购退货单"
        verbose_name_plural = verbose_name
        indexes = [
            models.Index(fields=['number', 'supplier']),
            models.Index(fields=['return_date', 'status']),
        ]

    def __str__(self):
        return f"{self.number} - {self.supplier.name}"

    @classmethod
    def get_number(cls):
        default_number = 'RET001'
        if instance := cls.objects.order_by('-sys_create_datetime').first():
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


class PurchaseReturnItem(RootModel):
    """采购退货单明细"""

    purchase_return = models.ForeignKey(
        to='core.PurchaseReturn',
        on_delete=models.CASCADE,
        related_name='items',
        verbose_name='采购退货单'
    )
    purchase_in_item = models.ForeignKey(
        to='core.PurchaseInItem',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='purchase_return_items',
        verbose_name='来源入库明细',
    )
    goods = models.ForeignKey(
        to='core.Goods',
        on_delete=models.PROTECT,
        related_name='purchase_return_items',
        verbose_name='商品'
    )
    batch = models.ForeignKey(
        to='core.Batch',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='purchase_return_items',
        verbose_name='批次'
    )
    quantity = models.DecimalField(max_digits=14, decimal_places=4, verbose_name='退货数量')
    unit = models.ForeignKey(
        to='core.GoodsUnit',
        on_delete=models.PROTECT,
        related_name='purchase_return_items',
        verbose_name='单位'
    )
    price = models.DecimalField(max_digits=12, decimal_places=2, verbose_name='单价')
    discount_rate = models.DecimalField(default=0, max_digits=8, decimal_places=2, verbose_name='折扣率(%)')
    discount_amount = models.DecimalField(default=0, max_digits=10, decimal_places=2, verbose_name='折扣金额')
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
        db_table = "purchase_return_item"
        verbose_name = "采购退货单明细"
        verbose_name_plural = verbose_name
