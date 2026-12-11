# -*- coding: utf-8 -*-
"""请假日：回写扣减 AttendanceDay 可报工时（钉钉/企微生态薄做）。"""
from decimal import Decimal

from django.db import models

from common.fu_model import RootModel


class LeaveRecord(RootModel):
    """员工按日请假；生效后扣减当日可报工时。"""

    STATUS_CHOICES = [
        ('active', '生效'),
        ('void', '作废'),
    ]
    SOURCE_CHOICES = [
        ('manual', '手工'),
        ('wecom', '企业微信'),
        ('dingtalk', '钉钉'),
    ]
    TYPE_CHOICES = [
        ('annual', '年假'),
        ('sick', '病假'),
        ('personal', '事假'),
        ('other', '其他'),
    ]

    employee = models.ForeignKey(
        'core.Employee',
        on_delete=models.CASCADE,
        related_name='leave_records',
        verbose_name='员工',
    )
    leave_date = models.DateField(db_index=True, verbose_name='请假日期')
    hours = models.DecimalField(
        default=Decimal('8'), max_digits=8, decimal_places=2, verbose_name='请假工时'
    )
    leave_type = models.CharField(
        max_length=16, choices=TYPE_CHOICES, default='personal', verbose_name='请假类型'
    )
    source = models.CharField(
        max_length=16, choices=SOURCE_CHOICES, default='manual', db_index=True, verbose_name='来源'
    )
    external_id = models.CharField(
        max_length=128, blank=True, default='', db_index=True, verbose_name='外部单号'
    )
    status = models.CharField(
        max_length=16, choices=STATUS_CHOICES, default='active', db_index=True, verbose_name='状态'
    )
    remark = models.CharField(max_length=256, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = 'hr_leave_record'
        ordering = ('-leave_date', '-sys_create_datetime')
        verbose_name = '请假记录'
        verbose_name_plural = verbose_name
        indexes = [
            models.Index(fields=['employee', 'leave_date'], name='hr_leave_emp_date_idx'),
            models.Index(fields=['source', 'external_id'], name='hr_leave_src_ext_idx'),
        ]
