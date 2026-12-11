# -*- coding: utf-8 -*-
"""S9：条码规则与工单/工序条码"""
from django.db import models

from common.fu_model import RootModel


class BarcodeRule(RootModel):
    """条码生成规则"""

    OBJECT_TYPE_CHOICES = [
        ('work_order', '工单'),
        ('work_order_op', '工序'),
        ('batch', '批次'),
    ]

    number = models.CharField(max_length=64, verbose_name='规则编号')
    name = models.CharField(max_length=128, verbose_name='规则名称')
    object_type = models.CharField(
        max_length=32, choices=OBJECT_TYPE_CHOICES, verbose_name='对象类型'
    )
    prefix = models.CharField(max_length=32, default='', verbose_name='前缀')
    # 模板占位：{number} {seq} {id}
    pattern = models.CharField(
        max_length=128,
        default='{prefix}{number}',
        verbose_name='码值模板',
    )
    is_active = models.BooleanField(default=True, verbose_name='启用')
    is_default = models.BooleanField(default=False, verbose_name='默认规则')
    remark = models.CharField(max_length=256, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = 'erp_barcode_rule'
        ordering = ('object_type', 'number')
        verbose_name = '条码规则'
        verbose_name_plural = verbose_name
        indexes = [
            models.Index(fields=['object_type', 'is_active']),
        ]

    def __str__(self):
        return f'{self.number} {self.name}'

    @classmethod
    def get_number(cls):
        from core.erp.number_service import next_number
        return next_number(cls, 'BR001')


class WorkOrderBarcode(RootModel):
    """工单/工序条码实例"""

    OBJECT_TYPE_CHOICES = [
        ('work_order', '工单'),
        ('work_order_op', '工序'),
    ]

    code = models.CharField(max_length=128, unique=True, verbose_name='码值')
    object_type = models.CharField(
        max_length=32, choices=OBJECT_TYPE_CHOICES, verbose_name='对象类型'
    )
    work_order = models.ForeignKey(
        'core.WorkOrder',
        on_delete=models.CASCADE,
        related_name='barcodes',
        verbose_name='工单',
    )
    work_order_op = models.ForeignKey(
        'core.WorkOrderOp',
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='barcodes',
        verbose_name='工单工序',
    )
    rule = models.ForeignKey(
        BarcodeRule,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='barcodes',
        verbose_name='生成规则',
    )
    print_count = models.PositiveIntegerField(default=0, verbose_name='打印次数')
    last_printed_at = models.DateTimeField(null=True, blank=True, verbose_name='最近打印')
    is_active = models.BooleanField(default=True, verbose_name='启用')
    remark = models.CharField(max_length=256, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = 'erp_work_order_barcode'
        ordering = ('object_type', 'sys_create_datetime')
        verbose_name = '工单条码'
        verbose_name_plural = verbose_name
        indexes = [
            models.Index(fields=['work_order', 'object_type']),
            models.Index(fields=['code']),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=['work_order'],
                condition=models.Q(object_type='work_order'),
                name='uniq_erp_barcode_work_order',
            ),
            models.UniqueConstraint(
                fields=['work_order_op'],
                condition=models.Q(object_type='work_order_op', work_order_op__isnull=False),
                name='uniq_erp_barcode_work_order_op',
            ),
        ]

    def __str__(self):
        return self.code


class BatchBarcode(RootModel):
    """批次条码实例（DM-05 P2）"""

    code = models.CharField(max_length=128, unique=True, verbose_name='码值')
    batch = models.ForeignKey(
        'core.Batch',
        on_delete=models.CASCADE,
        related_name='barcodes',
        verbose_name='批次',
    )
    goods = models.ForeignKey(
        'core.Goods',
        on_delete=models.PROTECT,
        related_name='batch_barcodes',
        verbose_name='物料',
    )
    warehouse = models.ForeignKey(
        'core.Warehouse',
        on_delete=models.PROTECT,
        related_name='batch_barcodes',
        verbose_name='仓库',
    )
    rule = models.ForeignKey(
        BarcodeRule,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='batch_barcodes',
        verbose_name='生成规则',
    )
    print_count = models.PositiveIntegerField(default=0, verbose_name='打印次数')
    last_printed_at = models.DateTimeField(null=True, blank=True, verbose_name='最近打印')
    is_active = models.BooleanField(default=True, verbose_name='启用')
    remark = models.CharField(max_length=256, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = 'erp_batch_barcode'
        ordering = ('-sys_create_datetime',)
        verbose_name = '批次条码'
        verbose_name_plural = verbose_name
        indexes = [
            models.Index(fields=['code']),
            models.Index(fields=['batch']),
            models.Index(fields=['goods', 'warehouse']),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=['batch'],
                name='uniq_erp_barcode_batch',
            ),
        ]

    def __str__(self):
        return self.code
