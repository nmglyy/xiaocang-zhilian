# -*- coding: utf-8 -*-
"""绩效结果薄做（非 OKR 套件）。"""
from decimal import Decimal

from django.db import models

from common.fu_model import RootModel


class PerformanceResult(RootModel):
    """周期绩效结果档。"""

    PERIOD_CHOICES = [
        ('year', '年度'),
        ('half', '半年度'),
        ('quarter', '季度'),
        ('month', '月度'),
    ]
    STATUS_CHOICES = [
        ('effective', '生效'),
        ('void', '作废'),
    ]

    number = models.CharField(max_length=32, verbose_name='结果单号')
    employee = models.ForeignKey(
        'core.Employee',
        on_delete=models.PROTECT,
        related_name='performance_results',
        verbose_name='员工',
    )
    period_year = models.PositiveSmallIntegerField(verbose_name='年度')
    period_type = models.CharField(
        max_length=16, choices=PERIOD_CHOICES, default='year', verbose_name='周期类型'
    )
    period_index = models.PositiveSmallIntegerField(
        default=0, verbose_name='周期序号', help_text='年=0；半年1-2；季1-4；月1-12'
    )
    grade = models.CharField(max_length=32, verbose_name='等级')
    score = models.DecimalField(
        max_digits=8, decimal_places=2, null=True, blank=True, default=None, verbose_name='分数'
    )
    status = models.CharField(
        max_length=16, choices=STATUS_CHOICES, default='effective', db_index=True, verbose_name='状态'
    )
    remark = models.CharField(max_length=512, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = 'hr_performance_result'
        ordering = ('-period_year', 'period_type', '-period_index', '-sys_create_datetime')
        verbose_name = '绩效结果'
        verbose_name_plural = verbose_name
        constraints = [
            models.UniqueConstraint(
                fields=['employee', 'period_year', 'period_type', 'period_index'],
                condition=models.Q(is_deleted=False) & ~models.Q(status='void'),
                name='uniq_hr_perf_emp_period_active',
            ),
        ]
        indexes = [
            models.Index(fields=['employee', 'period_year'], name='hr_perf_emp_year_idx'),
        ]

    @classmethod
    def get_number(cls):
        from core.erp.number_service import next_number

        return next_number(cls, 'PR001')
