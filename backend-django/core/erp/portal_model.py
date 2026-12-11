# -*- coding: utf-8 -*-
"""S69–S72：供应商门户模型 — 账号绑定、ASN 到货预报。"""
from django.db import models

from common.fu_model import RootModel


class SupplierPortalUser(RootModel):
    """外部用户与供应商一对一绑定（一人一家供应商）。"""

    user = models.OneToOneField(
        'core.User',
        on_delete=models.CASCADE,
        related_name='supplier_portal',
        verbose_name='门户用户',
    )
    supplier = models.ForeignKey(
        'core.Supplier',
        on_delete=models.PROTECT,
        related_name='portal_users',
        verbose_name='供应商',
    )
    is_active = models.BooleanField(default=True, verbose_name='启用')
    remark = models.CharField(max_length=256, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = 'erp_supplier_portal_user'
        verbose_name = '供应商门户账号'
        verbose_name_plural = verbose_name
        indexes = [
            models.Index(fields=['supplier', 'is_active']),
        ]


class SupplierAsn(RootModel):
    """供应商到货预报（ASN）：draft → submitted → accepted/rejected。"""

    STATUS_CHOICES = [
        ('draft', '草稿'),
        ('submitted', '已提交'),
        ('accepted', '已接受'),
        ('rejected', '已拒绝'),
        ('void', '已作废'),
    ]

    number = models.CharField(max_length=64, verbose_name='预报单号')
    supplier = models.ForeignKey(
        'core.Supplier',
        on_delete=models.PROTECT,
        related_name='asns',
        verbose_name='供应商',
    )
    purchase_order = models.ForeignKey(
        'core.PurchaseOrder',
        on_delete=models.PROTECT,
        related_name='asns',
        verbose_name='采购订单',
    )
    warehouse = models.ForeignKey(
        'core.Warehouse',
        on_delete=models.PROTECT,
        related_name='asns',
        verbose_name='入库仓库',
    )
    expected_date = models.DateField(null=True, blank=True, verbose_name='预计到货日')
    status = models.CharField(
        max_length=16, choices=STATUS_CHOICES, default='draft', verbose_name='状态'
    )
    reject_reason = models.CharField(max_length=512, null=True, blank=True, verbose_name='拒绝原因')
    purchase_in = models.ForeignKey(
        'core.PurchaseIn',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='source_asns',
        verbose_name='生成的入库草稿',
    )
    remark = models.CharField(max_length=512, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = 'erp_supplier_asn'
        ordering = ('-sys_create_datetime',)
        verbose_name = '供应商到货预报'
        verbose_name_plural = verbose_name
        indexes = [
            models.Index(fields=['supplier', 'status']),
            models.Index(fields=['purchase_order', 'status']),
        ]

    @classmethod
    def get_number(cls):
        from core.erp.number_service import next_number
        return next_number(cls, 'ASN001')


class SupplierAsnLine(RootModel):
    asn = models.ForeignKey(
        SupplierAsn,
        on_delete=models.CASCADE,
        related_name='lines',
        verbose_name='预报单',
    )
    purchase_order_item = models.ForeignKey(
        'core.PurchaseOrderItem',
        on_delete=models.PROTECT,
        related_name='asn_lines',
        verbose_name='采购订单行',
    )
    goods = models.ForeignKey(
        'core.Goods',
        on_delete=models.PROTECT,
        related_name='asn_lines',
        verbose_name='物料',
    )
    unit = models.ForeignKey(
        'core.GoodsUnit',
        on_delete=models.PROTECT,
        related_name='asn_lines',
        verbose_name='单位',
    )
    quantity = models.DecimalField(max_digits=14, decimal_places=4, verbose_name='预报数量')
    remark = models.CharField(max_length=256, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = 'erp_supplier_asn_line'
        ordering = ('id',)
        verbose_name = '到货预报行'
        verbose_name_plural = verbose_name
