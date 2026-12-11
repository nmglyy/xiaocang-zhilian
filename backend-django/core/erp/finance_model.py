#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time: 2025-12-31
@File: finance_model.py
@Desc: ERP财务管理模块 Model - 付款单、收款单、收支记录等模型
"""
"""
ERP财务管理模块 Model
"""
from django.db import models
from decimal import Decimal

from common.fu_model import RootModel
class Payment(RootModel):
    """付款单 - 供应商付款"""

    STATUS_CHOICES = [
        ('draft', '草稿'),
        ('pending', '待审核'),
        ('approved', '已审核'),
        ('completed', '已完成'),
        ('cancelled', '已取消'),
    ]

    number = models.CharField(max_length=64, verbose_name='付款单编号')
    supplier = models.ForeignKey(
        to='core.Supplier',
        on_delete=models.PROTECT,
        related_name='payments',
        verbose_name='供应商'
    )
    account = models.ForeignKey(
        to='core.Account',
        on_delete=models.PROTECT,
        related_name='payments',
        verbose_name='付款账户'
    )
    charge_item = models.ForeignKey(
        to='core.ChargeItem',
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='payments',
        verbose_name='收支项目'
    )
    payment_date = models.DateField(verbose_name='付款日期')
    handler = models.CharField(max_length=64, null=True, blank=True, verbose_name='经手人')
    dept = models.ForeignKey(
        to='core.Dept',
        on_delete=models.SET_NULL,
        db_constraint=False,
        null=True,
        blank=True,
        related_name='payments',
        verbose_name='业务部门',
    )
    project_id = models.CharField(max_length=36, null=True, blank=True, verbose_name='核算项目ID')
    project_name = models.CharField(max_length=128, null=True, blank=True, verbose_name='核算项目')
    total_amount = models.DecimalField(default=0, max_digits=16, decimal_places=2, verbose_name='付款总额')
    paid_amount = models.DecimalField(default=0, max_digits=16, decimal_places=2, verbose_name='已付金额')
    status = models.CharField(max_length=16, choices=STATUS_CHOICES, default='draft', verbose_name='付款单状态')
    remark = models.CharField(max_length=512, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = "payment"
        ordering = ("-payment_date", "-sys_create_datetime")
        verbose_name = "付款单"
        verbose_name_plural = verbose_name
        indexes = [
            models.Index(fields=['number', 'supplier']),
            models.Index(fields=['payment_date', 'status']),
        ]

    def __str__(self):
        return f"{self.number} - {self.supplier.name}"

    @classmethod
    def get_number(cls):
        from core.erp.number_service import next_number
        return next_number(cls, 'PAY001')


class PaymentItem(RootModel):
    """付款单明细"""

    SETTLE_CHOICES = [
        ('purchase_in', '采购入库'),
        ('opening', '期初往来'),
        ('advance', '预付'),
    ]

    payment = models.ForeignKey(
        to='core.Payment',
        on_delete=models.CASCADE,
        related_name='items',
        verbose_name='付款单'
    )
    purchase_order = models.ForeignKey(
        to='core.PurchaseOrder',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='payment_items',
        verbose_name='采购订单'
    )
    purchase_in = models.ForeignKey(
        to='core.PurchaseIn',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='payment_items',
        verbose_name='采购入库单'
    )
    settle_type = models.CharField(
        max_length=16,
        choices=SETTLE_CHOICES,
        blank=True,
        default='',
        verbose_name='结算类型',
    )
    amount = models.DecimalField(max_digits=16, decimal_places=2, verbose_name='付款金额')
    remark = models.CharField(max_length=512, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = "payment_item"
        verbose_name = "付款单明细"
        verbose_name_plural = verbose_name


class Receipt(RootModel):
    """收款单 - 客户收款"""

    STATUS_CHOICES = [
        ('draft', '草稿'),
        ('pending', '待审核'),
        ('approved', '已审核'),
        ('completed', '已完成'),
        ('cancelled', '已取消'),
    ]

    number = models.CharField(max_length=64, verbose_name='收款单编号')
    client = models.ForeignKey(
        to='core.Client',
        on_delete=models.PROTECT,
        related_name='receipts',
        verbose_name='客户'
    )
    account = models.ForeignKey(
        to='core.Account',
        on_delete=models.PROTECT,
        related_name='receipts',
        verbose_name='收款账户'
    )
    charge_item = models.ForeignKey(
        to='core.ChargeItem',
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='receipts',
        verbose_name='收支项目'
    )
    receipt_date = models.DateField(verbose_name='收款日期')
    handler = models.CharField(max_length=64, null=True, blank=True, verbose_name='经手人')
    dept = models.ForeignKey(
        to='core.Dept',
        on_delete=models.SET_NULL,
        db_constraint=False,
        null=True,
        blank=True,
        related_name='receipts',
        verbose_name='业务部门',
    )
    project_id = models.CharField(max_length=36, null=True, blank=True, verbose_name='核算项目ID')
    project_name = models.CharField(max_length=128, null=True, blank=True, verbose_name='核算项目')
    total_amount = models.DecimalField(default=0, max_digits=16, decimal_places=2, verbose_name='收款总额')
    received_amount = models.DecimalField(default=0, max_digits=16, decimal_places=2, verbose_name='已收金额')
    status = models.CharField(max_length=16, choices=STATUS_CHOICES, default='draft', verbose_name='收款单状态')
    remark = models.CharField(max_length=512, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = "receipt"
        ordering = ("-receipt_date", "-sys_create_datetime")
        verbose_name = "收款单"
        verbose_name_plural = verbose_name
        indexes = [
            models.Index(fields=['number', 'client']),
            models.Index(fields=['receipt_date', 'status']),
        ]

    def __str__(self):
        return f"{self.number} - {self.client.name}"

    @classmethod
    def get_number(cls):
        from core.erp.number_service import next_number
        return next_number(cls, 'REC001')


class ReceiptItem(RootModel):
    """收款单明细"""

    SETTLE_CHOICES = [
        ('sales_out', '销售出库'),
        ('opening', '期初往来'),
        ('advance', '预收'),
    ]

    receipt = models.ForeignKey(
        to='core.Receipt',
        on_delete=models.CASCADE,
        related_name='items',
        verbose_name='收款单'
    )
    sales_order = models.ForeignKey(
        to='core.SalesOrder',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='receipt_items',
        verbose_name='销售订单'
    )
    sales_out = models.ForeignKey(
        to='core.SalesOut',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='receipt_items',
        verbose_name='销售出库单'
    )
    settle_type = models.CharField(
        max_length=16,
        choices=SETTLE_CHOICES,
        blank=True,
        default='',
        verbose_name='结算类型',
    )
    amount = models.DecimalField(max_digits=16, decimal_places=2, verbose_name='收款金额')
    remark = models.CharField(max_length=512, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = "receipt_item"
        verbose_name = "收款单明细"
        verbose_name_plural = verbose_name


class ReturnRefund(RootModel):
    """Cash refund linked to a sales or purchase return."""

    TYPE_CHOICES = [('customer', '退客户款'), ('supplier', '收供应商退款')]
    STATUS_CHOICES = [
        ('draft', '草稿'),
        ('completed', '已完成'),
        ('cancelled', '已取消'),
    ]

    number = models.CharField(max_length=64, verbose_name='退款单号')
    refund_type = models.CharField(max_length=16, choices=TYPE_CHOICES, verbose_name='退款方向')
    sales_return = models.ForeignKey(
        'core.SalesReturn', on_delete=models.PROTECT, null=True, blank=True,
        related_name='refunds', verbose_name='销售退货单',
    )
    purchase_return = models.ForeignKey(
        'core.PurchaseReturn', on_delete=models.PROTECT, null=True, blank=True,
        related_name='refunds', verbose_name='采购退货单',
    )
    account = models.ForeignKey(
        'core.Account', on_delete=models.PROTECT, related_name='return_refunds', verbose_name='资金账户'
    )
    refund_date = models.DateField(verbose_name='退款日期')
    amount = models.DecimalField(max_digits=16, decimal_places=2, verbose_name='退款金额')
    status = models.CharField(max_length=16, choices=STATUS_CHOICES, default='draft', verbose_name='状态')
    voucher_id = models.CharField(max_length=36, null=True, blank=True, verbose_name='凭证ID')
    remark = models.CharField(max_length=512, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = 'erp_return_refund'
        ordering = ('-refund_date', '-sys_create_datetime')
        indexes = [models.Index(fields=['refund_type', 'status', 'refund_date'], name='erp_return_refund_idx')]

    @classmethod
    def get_number(cls):
        from core.erp.number_service import next_number
        return next_number(cls, 'RFD001')


class Charge(RootModel):
    """收支记录 - 其他收支"""

    TYPE_CHOICES = [
        ('income', '收入'),
        ('expenditure', '支出'),
    ]

    STATUS_CHOICES = [
        ('draft', '草稿'),
        ('pending', '待审核'),
        ('approved', '已审核'),
        ('completed', '已完成'),
        ('cancelled', '已取消'),
    ]

    number = models.CharField(max_length=64, verbose_name='单据编号')
    type = models.CharField(max_length=16, choices=TYPE_CHOICES, verbose_name='收支类型')
    account = models.ForeignKey(
        to='core.Account',
        on_delete=models.PROTECT,
        related_name='charges',
        verbose_name='收支账户'
    )
    charge_item = models.ForeignKey(
        to='core.ChargeItem',
        on_delete=models.PROTECT,
        related_name='charges',
        verbose_name='收支项目'
    )
    charge_date = models.DateField(verbose_name='收支日期')
    amount = models.DecimalField(max_digits=16, decimal_places=2, verbose_name='金额')
    dept = models.ForeignKey(
        to='core.Dept',
        on_delete=models.SET_NULL,
        db_constraint=False,
        null=True,
        blank=True,
        related_name='charges',
        verbose_name='业务部门',
    )
    project_id = models.CharField(max_length=36, null=True, blank=True, verbose_name='核算项目ID')
    project_name = models.CharField(max_length=128, null=True, blank=True, verbose_name='核算项目')
    status = models.CharField(max_length=16, choices=STATUS_CHOICES, default='draft', verbose_name='单据状态')
    remark = models.CharField(max_length=512, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = "charge"
        ordering = ("-charge_date", "-sys_create_datetime")
        verbose_name = "收支记录"
        verbose_name_plural = verbose_name
        indexes = [
            models.Index(fields=['number', 'type']),
            models.Index(fields=['charge_date', 'status']),
        ]

    def __str__(self):
        return f"{self.number} - {self.get_type_display()}"

    @classmethod
    def get_number(cls):
        from core.erp.number_service import next_number
        return next_number(cls, 'CHG001')


class AccountTransfer(RootModel):
    """账户转账"""

    number = models.CharField(max_length=64, verbose_name='转账单编号')
    out_account = models.ForeignKey(
        to='core.Account',
        on_delete=models.PROTECT,
        related_name='out_account_transfers',
        verbose_name='转出账户'
    )
    in_account = models.ForeignKey(
        to='core.Account',
        on_delete=models.PROTECT,
        related_name='in_account_transfers',
        verbose_name='转入账户'
    )
    transfer_amount = models.DecimalField(max_digits=16, decimal_places=2, verbose_name='转账金额')
    service_charge = models.DecimalField(default=0, max_digits=16, decimal_places=2, verbose_name='手续费')
    transfer_date = models.DateField(verbose_name='转账日期')
    remark = models.CharField(max_length=512, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = "account_transfer"
        ordering = ("-transfer_date", "-sys_create_datetime")
        verbose_name = "账户转账"
        verbose_name_plural = verbose_name
        indexes = [
            models.Index(fields=['number', 'transfer_date']),
        ]

    def __str__(self):
        return f"{self.number} - {self.out_account.name} -> {self.in_account.name}"

    @classmethod
    def get_number(cls):
        from core.erp.number_service import next_number
        return next_number(cls, 'TRF001')
