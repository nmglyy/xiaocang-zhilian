# -*- coding: utf-8 -*-
"""HR 员工档案（业财人主数据，独立于登录账号）。"""
from decimal import Decimal

from django.db import models

from common.fu_model import RootModel


class Employee(RootModel):
    """员工档案 — 人侧供给；账号绑定可选。"""

    STATUS_CHOICES = [
        ('active', '在职'),
        ('probation', '试用'),
        ('left', '离职'),
    ]

    code = models.CharField(max_length=32, verbose_name='工号', db_index=True)
    name = models.CharField(max_length=64, verbose_name='姓名', db_index=True)
    dept = models.ForeignKey(
        to='core.Dept',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='hr_employees',
        verbose_name='部门',
    )
    post = models.ForeignKey(
        to='core.Post',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='hr_employees',
        verbose_name='岗位',
    )
    user = models.ForeignKey(
        to='core.User',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='hr_employees',
        verbose_name='绑定账号',
    )
    status = models.CharField(
        max_length=16, choices=STATUS_CHOICES, default='active', db_index=True, verbose_name='状态'
    )
    hire_date = models.DateField(null=True, blank=True, verbose_name='入职日期')
    leave_date = models.DateField(null=True, blank=True, verbose_name='离职日期')
    grade_code = models.CharField(max_length=32, blank=True, default='', verbose_name='职级编码')
    grade_name = models.CharField(max_length=64, blank=True, default='', verbose_name='职级名称')
    hourly_rate = models.DecimalField(
        default=Decimal('0'), max_digits=14, decimal_places=2, verbose_name='默认小时费率'
    )
    can_timesheet = models.BooleanField(default=True, verbose_name='允许项目报工')
    mobile = models.CharField(max_length=32, blank=True, default='', verbose_name='手机')
    remark = models.CharField(max_length=256, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = 'hr_employee'
        ordering = ('code',)
        verbose_name = '员工档案'
        verbose_name_plural = verbose_name
        constraints = [
            models.UniqueConstraint(
                fields=['code'],
                condition=models.Q(is_deleted=False),
                name='uniq_hr_employee_code_active',
            ),
        ]
        indexes = [
            models.Index(fields=['status', 'can_timesheet'], name='hr_emp_status_ts_idx'),
        ]

    def __str__(self):
        return f'{self.code} {self.name}'

    @classmethod
    def get_number(cls):
        from core.erp.number_service import next_number

        return next_number(cls, 'E001')

    @property
    def is_reportable(self) -> bool:
        return self.status in ('active', 'probation') and bool(self.can_timesheet) and not self.is_deleted
