#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time: 2025-12-31
@File: stock_operation_model.py
@Desc: ERP库存操作模块 Model - 入库、出库、调拨、盘点等模型
"""
"""
ERP库存操作模块 Model
"""
from django.db import models
from decimal import Decimal
import re

from common.fu_model import RootModel


# ==================== 其他入库单 ====================

class OtherIn(RootModel):
    """其他入库单 - 非采购入库（如：退货入库、盘盈入库、调拨入库等）"""

    TYPE_CHOICES = [
        ('return', '退货入库'),
        ('overage', '盘盈入库'),
        ('transfer_in', '调拨入库'),
        ('production', '生产入库'),
        ('other', '其他入库'),
    ]

    STATUS_CHOICES = [
        ('draft', '草稿'),
        ('pending', '待审核'),
        ('approved', '已审核'),
        ('completed', '已完成'),
        ('cancelled', '已取消'),
    ]

    number = models.CharField(max_length=64, verbose_name='入库单编号')
    type = models.CharField(max_length=16, choices=TYPE_CHOICES, verbose_name='入库类型')
    warehouse = models.ForeignKey(
        to='core.Warehouse',
        on_delete=models.PROTECT,
        related_name='other_ins',
        verbose_name='入库仓库'
    )
    in_date = models.DateField(verbose_name='入库日期')
    total_quantity = models.DecimalField(default=0, max_digits=14, decimal_places=4, verbose_name='入库数量')
    status = models.CharField(max_length=16, choices=STATUS_CHOICES, default='draft', verbose_name='单据状态')
    remark = models.CharField(max_length=512, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = "other_in"
        ordering = ("-in_date", "-sys_create_datetime")
        verbose_name = "其他入库单"
        verbose_name_plural = verbose_name
        indexes = [
            models.Index(fields=['number', 'type']),
            models.Index(fields=['in_date', 'status']),
        ]

    def __str__(self):
        return f"{self.number} - {self.get_type_display()}"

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



class OtherInItem(RootModel):
    """其他入库单明细"""

    other_in = models.ForeignKey(
        to='core.OtherIn',
        on_delete=models.CASCADE,
        related_name='items',
        verbose_name='其他入库单'
    )
    goods = models.ForeignKey(
        to='core.Goods',
        on_delete=models.PROTECT,
        related_name='other_in_items',
        verbose_name='商品'
    )
    batch = models.ForeignKey(
        to='core.Batch',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='other_in_items',
        verbose_name='批次'
    )
    batch_number = models.CharField(max_length=64, null=True, blank=True, verbose_name='批次号')
    supplier_batch_no = models.CharField(max_length=64, null=True, blank=True, verbose_name='供应商批次号')
    production_date = models.DateField(null=True, blank=True, verbose_name='生产日期')
    expiration_date = models.DateField(null=True, blank=True, verbose_name='到期日期')
    quantity = models.DecimalField(default=0, max_digits=14, decimal_places=4, verbose_name='入库数量')
    # S34：库位（可选）
    location = models.ForeignKey(
        to='core.StorageLocation',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='other_in_items',
        verbose_name='库位'
    )
    unit = models.ForeignKey(
        to='core.GoodsUnit',
        on_delete=models.PROTECT,
        related_name='other_in_items',
        verbose_name='单位'
    )
    price = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True, verbose_name='单价')
    amount = models.DecimalField(max_digits=12, decimal_places=2, default=0, verbose_name='金额')
    remark = models.CharField(max_length=512, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = "other_in_item"
        verbose_name = "其他入库单明细"
        verbose_name_plural = verbose_name


# ==================== 其他出库单 ====================

class OtherOut(RootModel):
    """其他出库单 - 非销售出库（如：领料出库、盘亏出库、调拨出库等）"""

    TYPE_CHOICES = [
        ('material', '领料出库'),
        ('subcontract', '委外发料'),
        ('shortage', '盘亏出库'),
        ('transfer_out', '调拨出库'),
        ('scrap', '报废出库'),
        ('other', '其他出库'),
    ]

    STATUS_CHOICES = [
        ('draft', '草稿'),
        ('pending', '待审核'),
        ('approved', '已审核'),
        ('completed', '已完成'),
        ('cancelled', '已取消'),
    ]

    number = models.CharField(max_length=64, verbose_name='出库单编号')
    type = models.CharField(max_length=16, choices=TYPE_CHOICES, verbose_name='出库类型')
    warehouse = models.ForeignKey(
        to='core.Warehouse',
        on_delete=models.PROTECT,
        related_name='other_outs',
        verbose_name='出库仓库'
    )
    out_date = models.DateField(verbose_name='出库日期')
    project_id = models.CharField(max_length=36, null=True, blank=True, verbose_name='核算项目ID')
    project_name = models.CharField(max_length=128, null=True, blank=True, verbose_name='核算项目')
    total_quantity = models.DecimalField(default=0, max_digits=14, decimal_places=4, verbose_name='出库数量')
    status = models.CharField(max_length=16, choices=STATUS_CHOICES, default='draft', verbose_name='单据状态')
    remark = models.CharField(max_length=512, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = "other_out"
        ordering = ("-out_date", "-sys_create_datetime")
        verbose_name = "其他出库单"
        verbose_name_plural = verbose_name
        indexes = [
            models.Index(fields=['number', 'type']),
            models.Index(fields=['out_date', 'status']),
        ]

    def __str__(self):
        return f"{self.number} - {self.get_type_display()}"


    @classmethod
    def get_number(cls):
        default_number = 'OUT001'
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



class OtherOutItem(RootModel):
    """其他出库单明细"""

    other_out = models.ForeignKey(
        to='core.OtherOut',
        on_delete=models.CASCADE,
        related_name='items',
        verbose_name='其他出库单'
    )
    goods = models.ForeignKey(
        to='core.Goods',
        on_delete=models.PROTECT,
        related_name='other_out_items',
        verbose_name='商品'
    )
    batch = models.ForeignKey(
        to='core.Batch',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='other_out_items',
        verbose_name='批次'
    )
    quantity = models.DecimalField(default=0, max_digits=14, decimal_places=4, verbose_name='出库数量')
    # S34：库位（可选）
    location = models.ForeignKey(
        to='core.StorageLocation',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='other_out_items',
        verbose_name='库位'
    )
    unit = models.ForeignKey(
        to='core.GoodsUnit',
        on_delete=models.PROTECT,
        related_name='other_out_items',
        verbose_name='单位'
    )
    price = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True, verbose_name='单价')
    amount = models.DecimalField(max_digits=12, decimal_places=2, default=0, verbose_name='金额')
    cost_price = models.DecimalField(
        max_digits=12, decimal_places=4, null=True, blank=True, verbose_name='成本单价'
    )
    remark = models.CharField(max_length=512, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = "other_out_item"
        verbose_name = "其他出库单明细"
        verbose_name_plural = verbose_name


# ==================== 调拨单 ====================

class TransferOrder(RootModel):
    """调拨单 - 仓库间商品调拨"""

    STATUS_CHOICES = [
        ('draft', '草稿'),
        ('pending', '待审核'),
        ('approved', '已审核'),
        ('transferring', '调拨中'),
        ('completed', '已完成'),
        ('cancelled', '已取消'),
    ]

    number = models.CharField(max_length=64, verbose_name='调拨单编号')
    out_warehouse = models.ForeignKey(
        to='core.Warehouse',
        on_delete=models.PROTECT,
        related_name='transfer_outs',
        verbose_name='调出仓库'
    )
    in_warehouse = models.ForeignKey(
        to='core.Warehouse',
        on_delete=models.PROTECT,
        related_name='transfer_ins',
        verbose_name='调入仓库'
    )
    transfer_date = models.DateField(verbose_name='调拨日期')
    total_quantity = models.DecimalField(default=0, max_digits=14, decimal_places=4, verbose_name='调拨数量')
    status = models.CharField(max_length=16, choices=STATUS_CHOICES, default='draft', verbose_name='单据状态')
    remark = models.CharField(max_length=512, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = "transfer_order"
        ordering = ("-transfer_date", "-sys_create_datetime")
        verbose_name = "调拨单"
        verbose_name_plural = verbose_name
        indexes = [
            models.Index(fields=['number', 'out_warehouse', 'in_warehouse']),
            models.Index(fields=['transfer_date', 'status']),
        ]

    @classmethod
    def get_number(cls):
        default_number = 'TR001'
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


    def __str__(self):
        return f"{self.number} - {self.out_warehouse.name} → {self.in_warehouse.name}"


class TransferOrderItem(RootModel):
    """调拨单明细"""

    transfer_order = models.ForeignKey(
        to='core.TransferOrder',
        on_delete=models.CASCADE,
        related_name='items',
        verbose_name='调拨单'
    )
    goods = models.ForeignKey(
        to='core.Goods',
        on_delete=models.PROTECT,
        related_name='transfer_order_items',
        verbose_name='商品'
    )
    batch = models.ForeignKey(
        to='core.Batch',
        on_delete=models.PROTECT,
        related_name='transfer_order_items',
        null=True,
        blank=True,
        verbose_name='批次'
    )
    quantity = models.DecimalField(default=0, max_digits=14, decimal_places=4, verbose_name='调拨数量')
    # S34：调出/调入库位（可选）
    from_location = models.ForeignKey(
        to='core.StorageLocation',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='transfer_from_items',
        verbose_name='调出库位'
    )
    to_location = models.ForeignKey(
        to='core.StorageLocation',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='transfer_to_items',
        verbose_name='调入库位'
    )
    unit = models.ForeignKey(
        to='core.GoodsUnit',
        on_delete=models.PROTECT,
        related_name='transfer_order_items',
        verbose_name='单位'
    )
    remark = models.CharField(max_length=512, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = "transfer_order_item"
        verbose_name = "调拨单明细"
        verbose_name_plural = verbose_name


# ==================== 盘点单 ====================

class StockCheckOrder(RootModel):
    """盘点单 - 库存盘点"""

    STATUS_CHOICES = [
        ('draft', '草稿'),
        ('checking', '盘点中'),
        ('checked', '已盘点'),
        ('approved', '已审核'),
        ('completed', '已完成'),
        ('cancelled', '已取消'),
    ]

    number = models.CharField(max_length=64, verbose_name='盘点单编号')
    warehouse = models.ForeignKey(
        to='core.Warehouse',
        on_delete=models.PROTECT,
        related_name='stock_checks',
        verbose_name='盘点仓库'
    )
    handler = models.CharField(max_length=64, null=True, blank=True, verbose_name='经手人')
    dept = models.ForeignKey(
        to='core.Dept',
        on_delete=models.SET_NULL,
        db_constraint=False,
        null=True,
        blank=True,
        related_name='stock_checks',
        verbose_name='业务部门',
    )
    check_date = models.DateField(verbose_name='盘点日期')
    profit_quantity = models.DecimalField(default=0, max_digits=14, decimal_places=4, verbose_name='盘盈数量')
    profit_amount = models.DecimalField(default=0, max_digits=12, decimal_places=2, verbose_name='盘盈金额')
    loss_quantity = models.DecimalField(default=0, max_digits=14, decimal_places=4, verbose_name='盘亏数量')
    loss_amount = models.DecimalField(default=0, max_digits=12, decimal_places=2, verbose_name='盘亏金额')
    status = models.CharField(max_length=16, choices=STATUS_CHOICES, default='draft', verbose_name='单据状态')
    remark = models.CharField(max_length=512, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = "stock_check_order"
        ordering = ("-check_date", "-sys_create_datetime")
        verbose_name = "盘点单"
        verbose_name_plural = verbose_name
        indexes = [
            models.Index(fields=['number', 'warehouse']),
            models.Index(fields=['check_date', 'status']),
        ]

    def __str__(self):
        return f"{self.number} - {self.warehouse.name}"

    @classmethod
    def get_number(cls):
        default_number = 'SC001'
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



class StockCheckOrderItem(RootModel):
    """盘点单明细"""

    TYPE_CHOICES = [
        ('normal', '正常'),
        ('profit', '盘盈'),
        ('loss', '盘亏'),
    ]

    stock_check_order = models.ForeignKey(
        to='core.StockCheckOrder',
        on_delete=models.CASCADE,
        related_name='items',
        verbose_name='盘点单'
    )
    goods = models.ForeignKey(
        to='core.Goods',
        on_delete=models.PROTECT,
        related_name='stock_check_items',
        verbose_name='商品'
    )
    batch = models.ForeignKey(
        to='core.Batch',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='stock_check_items',
        verbose_name='批次'
    )
    book_quantity = models.DecimalField(max_digits=14, decimal_places=4, verbose_name='账面数量')
    check_quantity = models.DecimalField(max_digits=14, decimal_places=4, verbose_name='实盘数量')
    diff_quantity = models.DecimalField(max_digits=14, decimal_places=4, verbose_name='差异数量')
    type = models.CharField(max_length=16, choices=TYPE_CHOICES, verbose_name='盘点类型')
    # S34 二期：差异归属库位（可选，盘盈亏经 create_flow 同步库位存量）
    location = models.ForeignKey(
        to='core.StorageLocation',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='stock_check_items',
        verbose_name='库位'
    )
    unit = models.ForeignKey(
        to='core.GoodsUnit',
        on_delete=models.PROTECT,
        related_name='stock_check_items',
        verbose_name='单位'
    )
    price = models.DecimalField(max_digits=12, decimal_places=2, verbose_name='单价')
    amount = models.DecimalField(max_digits=12, decimal_places=2, verbose_name='差异金额')
    remark = models.CharField(max_length=512, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = "stock_check_order_item"
        verbose_name = "盘点单明细"
        verbose_name_plural = verbose_name
