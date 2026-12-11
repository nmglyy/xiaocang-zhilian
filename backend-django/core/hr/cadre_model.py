# -*- coding: utf-8 -*-
"""干部任免留痕（国资薄做，非全套干部系统）。"""
from django.db import models

from common.fu_model import RootModel


class CadreAppointment(RootModel):
    """任免事项登记。"""

    ACTION_CHOICES = [
        ('appoint', '任职'),
        ('remove', '免职'),
        ('transfer', '调任'),
        ('promote', '提拔'),
        ('demote', '降职'),
        ('other', '其他'),
    ]
    STATUS_CHOICES = [
        ('effective', '生效'),
        ('void', '作废'),
    ]

    number = models.CharField(max_length=32, verbose_name='任免单号')
    employee = models.ForeignKey(
        'core.Employee',
        on_delete=models.PROTECT,
        related_name='cadre_appointments',
        verbose_name='员工',
    )
    action = models.CharField(max_length=16, choices=ACTION_CHOICES, default='appoint', verbose_name='任免类型')
    title_from = models.CharField(max_length=128, blank=True, default='', verbose_name='原职务')
    title_to = models.CharField(max_length=128, blank=True, default='', verbose_name='新职务')
    dept_from_name = models.CharField(max_length=128, blank=True, default='', verbose_name='原部门')
    dept_to_name = models.CharField(max_length=128, blank=True, default='', verbose_name='新部门')
    effective_date = models.DateField(verbose_name='生效日期')
    decision_org = models.CharField(max_length=128, blank=True, default='', verbose_name='决定机关')
    doc_ref = models.CharField(max_length=128, blank=True, default='', verbose_name='文号')
    status = models.CharField(
        max_length=16, choices=STATUS_CHOICES, default='effective', db_index=True, verbose_name='状态'
    )
    remark = models.CharField(max_length=512, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = 'hr_cadre_appointment'
        ordering = ('-effective_date', '-sys_create_datetime')
        verbose_name = '干部任免'
        verbose_name_plural = verbose_name
        indexes = [
            models.Index(fields=['employee', 'effective_date'], name='hr_cadre_emp_date_idx'),
        ]

    @classmethod
    def get_number(cls):
        from core.erp.number_service import next_number

        return next_number(cls, 'CA001')
