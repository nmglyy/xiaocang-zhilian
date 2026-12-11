# -*- coding: utf-8 -*-
"""S8：人工/制费费率、分摊单、约当系数"""
from django.db import models

from common.fu_model import RootModel


class LaborRate(RootModel):
    """工时费率（人工 / 制费）"""

    RATE_TYPE_CHOICES = [
        ('labor', '人工'),
        ('overhead', '制造费用'),
    ]

    number = models.CharField(max_length=64, verbose_name='费率编号')
    name = models.CharField(max_length=128, verbose_name='名称')
    rate_type = models.CharField(
        max_length=16, choices=RATE_TYPE_CHOICES, default='labor', verbose_name='费率类型'
    )
    work_center = models.ForeignKey(
        'core.WorkCenter',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='labor_rates',
        verbose_name='工作中心',
    )
    hourly_rate = models.DecimalField(max_digits=14, decimal_places=4, verbose_name='小时费率')
    is_active = models.BooleanField(default=True, verbose_name='启用')
    remark = models.CharField(max_length=256, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = 'erp_labor_rate'
        ordering = ('rate_type', 'number')
        verbose_name = '工时费率'
        verbose_name_plural = verbose_name
        indexes = [
            models.Index(fields=['rate_type', 'is_active']),
            models.Index(fields=['work_center', 'rate_type']),
        ]

    def __str__(self):
        return f'{self.number} {self.name}'

    @classmethod
    def get_number(cls):
        from core.erp.number_service import next_number
        return next_number(cls, 'LR001')


class EquivalentFactor(RootModel):
    """约当产量系数"""

    number = models.CharField(max_length=64, verbose_name='编号')
    name = models.CharField(max_length=128, verbose_name='名称')
    material_pct = models.DecimalField(
        default=100, max_digits=8, decimal_places=2, verbose_name='材料约当%(在制)'
    )
    conversion_pct = models.DecimalField(
        default=50, max_digits=8, decimal_places=2, verbose_name='加工约当%(在制)'
    )
    is_default = models.BooleanField(default=False, verbose_name='默认')
    is_active = models.BooleanField(default=True, verbose_name='启用')
    remark = models.CharField(max_length=256, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = 'erp_equivalent_factor'
        ordering = ('-is_default', 'number')
        verbose_name = '约当系数'
        verbose_name_plural = verbose_name

    @classmethod
    def get_number(cls):
        from core.erp.number_service import next_number
        return next_number(cls, 'EQ001')


class WoCostAlloc(RootModel):
    """工单成本分摊单（人工归集 / 制费分摊）"""

    COST_TYPE_CHOICES = [
        ('labor', '人工'),
        ('overhead', '制造费用'),
    ]
    BASIS_CHOICES = [
        ('hours', '工时'),
        ('qty', '产量'),
        ('machine_hours', '机时'),
    ]
    STATUS_CHOICES = [
        ('draft', '草稿'),
        ('posted', '已过账'),
        ('voided', '已作废'),
    ]

    number = models.CharField(max_length=64, verbose_name='分摊单号')
    alloc_date = models.DateField(verbose_name='分摊日期')
    cost_type = models.CharField(max_length=16, choices=COST_TYPE_CHOICES, verbose_name='费用类型')
    basis = models.CharField(
        max_length=16, choices=BASIS_CHOICES, default='hours', verbose_name='分摊基准'
    )
    status = models.CharField(
        max_length=16, choices=STATUS_CHOICES, default='draft', verbose_name='状态'
    )
    pool_amount = models.DecimalField(
        default=0, max_digits=14, decimal_places=2, verbose_name='待分摊金额'
    )
    total_amount = models.DecimalField(
        default=0, max_digits=14, decimal_places=2, verbose_name='分摊合计'
    )
    period_start = models.DateField(null=True, blank=True, verbose_name='期间起')
    period_end = models.DateField(null=True, blank=True, verbose_name='期间止')
    voucher_id = models.CharField(max_length=36, null=True, blank=True, verbose_name='凭证ID')
    voucher_number = models.CharField(max_length=64, null=True, blank=True, verbose_name='凭证号')
    remark = models.CharField(max_length=512, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = 'erp_wo_cost_alloc'
        ordering = ('-sys_create_datetime',)
        verbose_name = '工单成本分摊'
        verbose_name_plural = verbose_name
        indexes = [
            models.Index(fields=['number']),
            models.Index(fields=['cost_type', 'status']),
            models.Index(fields=['alloc_date']),
        ]

    @classmethod
    def get_number(cls):
        from core.erp.number_service import next_number
        return next_number(cls, 'CA001')


class WoCostAllocLine(RootModel):
    """分摊明细"""

    alloc = models.ForeignKey(
        WoCostAlloc, on_delete=models.CASCADE, related_name='lines', verbose_name='分摊单'
    )
    work_order = models.ForeignKey(
        'core.WorkOrder',
        on_delete=models.PROTECT,
        related_name='cost_alloc_lines',
        verbose_name='工单',
    )
    work_center = models.ForeignKey(
        'core.WorkCenter',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='cost_alloc_lines',
        verbose_name='工作中心',
    )
    basis_value = models.DecimalField(
        default=0, max_digits=14, decimal_places=4, verbose_name='分摊基数'
    )
    hours = models.DecimalField(default=0, max_digits=14, decimal_places=4, verbose_name='工时')
    rate = models.DecimalField(default=0, max_digits=14, decimal_places=4, verbose_name='费率')
    amount = models.DecimalField(default=0, max_digits=14, decimal_places=2, verbose_name='金额')
    remark = models.CharField(max_length=256, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = 'erp_wo_cost_alloc_line'
        ordering = ('sys_create_datetime',)
        verbose_name = '成本分摊明细'
        verbose_name_plural = verbose_name
