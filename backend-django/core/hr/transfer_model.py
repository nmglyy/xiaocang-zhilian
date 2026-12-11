# -*- coding: utf-8 -*-
"""员工调岗/调部门单（H2-02 薄做）。"""
from decimal import Decimal

from django.db import models

from common.fu_model import RootModel


class EmployeeTransfer(RootModel):
    """调岗单：快照 from/to，生效后回写档案；历史报工不改。"""

    STATUS_CHOICES = [
        ('scheduled', '待生效'),
        ('effective', '已生效'),
        ('void', '作废'),
    ]

    number = models.CharField(max_length=32, verbose_name='调岗单号')
    employee = models.ForeignKey(
        'core.Employee',
        on_delete=models.PROTECT,
        related_name='transfers',
        verbose_name='员工',
    )
    effective_date = models.DateField(verbose_name='生效日期')
    dept_from = models.ForeignKey(
        'core.Dept',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='+',
        verbose_name='原部门',
    )
    dept_to = models.ForeignKey(
        'core.Dept',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='+',
        verbose_name='新部门',
    )
    post_from = models.ForeignKey(
        'core.Post',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='+',
        verbose_name='原岗位',
    )
    post_to = models.ForeignKey(
        'core.Post',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='+',
        verbose_name='新岗位',
    )
    hourly_rate_from = models.DecimalField(
        max_digits=14, decimal_places=2, default=Decimal('0'), verbose_name='原小时费率'
    )
    hourly_rate_to = models.DecimalField(
        max_digits=14, decimal_places=2, default=Decimal('0'), verbose_name='新小时费率'
    )
    grade_code_from = models.CharField(max_length=32, blank=True, default='', verbose_name='原职级编码')
    grade_code_to = models.CharField(max_length=32, blank=True, default='', verbose_name='新职级编码')
    grade_name_from = models.CharField(max_length=64, blank=True, default='', verbose_name='原职级名称')
    grade_name_to = models.CharField(max_length=64, blank=True, default='', verbose_name='新职级名称')
    status = models.CharField(
        max_length=16, choices=STATUS_CHOICES, default='scheduled', db_index=True, verbose_name='状态'
    )
    applied_at = models.DateTimeField(null=True, blank=True, verbose_name='生效时间')
    remark = models.CharField(max_length=512, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = 'hr_employee_transfer'
        ordering = ('-effective_date', '-sys_create_datetime')
        verbose_name = '员工调岗'
        verbose_name_plural = verbose_name
        indexes = [
            models.Index(fields=['employee', 'effective_date'], name='hr_xfer_emp_date_idx'),
            models.Index(fields=['status', 'effective_date'], name='hr_xfer_status_date_idx'),
        ]

    @classmethod
    def get_number(cls):
        from core.erp.number_service import next_number

        return next_number(cls, 'XF001')
