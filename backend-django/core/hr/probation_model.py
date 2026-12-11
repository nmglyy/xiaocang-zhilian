# -*- coding: utf-8 -*-
"""试用期转正（北森式组织人事薄做；本平台 Web）。"""
from decimal import Decimal

from django.db import models

from common.fu_model import RootModel


class ProbationConfirm(RootModel):
    """试用期转正/延期/不通过办理单。"""

    RESULT_CHOICES = [
        ('pass', '转正通过'),
        ('extend', '延期试用'),
        ('fail', '不通过'),
    ]
    STATUS_CHOICES = [
        ('effective', '已生效'),
        ('void', '作废'),
    ]

    number = models.CharField(max_length=32, verbose_name='单据号')
    employee = models.ForeignKey(
        'core.Employee',
        on_delete=models.PROTECT,
        related_name='probation_confirms',
        verbose_name='员工',
    )
    effective_date = models.DateField(verbose_name='生效日期')
    result = models.CharField(
        max_length=16, choices=RESULT_CHOICES, default='pass', verbose_name='结论'
    )
    status_from = models.CharField(max_length=16, blank=True, default='', verbose_name='原状态')
    status_to = models.CharField(max_length=16, blank=True, default='', verbose_name='新状态')
    grade_code_to = models.CharField(max_length=32, blank=True, default='', verbose_name='转正职级编码')
    grade_name_to = models.CharField(max_length=64, blank=True, default='', verbose_name='转正职级名称')
    hourly_rate_to = models.DecimalField(
        max_digits=14, decimal_places=2, null=True, blank=True, verbose_name='转正小时费率'
    )
    extend_months = models.PositiveSmallIntegerField(default=0, verbose_name='延期月数')
    status = models.CharField(
        max_length=16, choices=STATUS_CHOICES, default='effective', db_index=True, verbose_name='单据状态'
    )
    remark = models.CharField(max_length=512, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = 'hr_probation_confirm'
        ordering = ('-effective_date', '-sys_create_datetime')
        verbose_name = '试用期转正'
        verbose_name_plural = verbose_name
        indexes = [
            models.Index(fields=['employee', 'effective_date'], name='hr_prob_emp_date_idx'),
        ]

    @classmethod
    def get_number(cls):
        from core.erp.number_service import next_number

        return next_number(cls, 'PC001')
