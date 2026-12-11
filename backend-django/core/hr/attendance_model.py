# -*- coding: utf-8 -*-
"""出勤汇总：形成可报工时供给。"""
from decimal import Decimal

from django.db import models

from common.fu_model import RootModel


class AttendanceDay(RootModel):
    """员工按日可报工时（考勤供给，非硬件打卡明细）。"""

    employee = models.ForeignKey(
        'core.Employee',
        on_delete=models.CASCADE,
        related_name='attendance_days',
        verbose_name='员工',
    )
    work_date = models.DateField(db_index=True, verbose_name='日期')
    available_hours = models.DecimalField(
        default=Decimal('8'), max_digits=8, decimal_places=2, verbose_name='可报工时'
    )
    remark = models.CharField(max_length=256, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = 'hr_attendance_day'
        ordering = ('-work_date', '-sys_create_datetime')
        verbose_name = '出勤日'
        verbose_name_plural = verbose_name
        constraints = [
            models.UniqueConstraint(
                fields=['employee', 'work_date'],
                condition=models.Q(is_deleted=False),
                name='uniq_hr_attendance_employee_day',
            ),
        ]
