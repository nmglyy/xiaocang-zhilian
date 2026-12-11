# -*- coding: utf-8 -*-
"""劳动合同（北森式组织人事薄做；本平台 Web，非独立 App）。"""
from django.db import models

from common.fu_model import RootModel


class LaborContract(RootModel):
    """员工劳动合同登记与状态。"""

    TYPE_CHOICES = [
        ('fixed', '固定期限'),
        ('open', '无固定期限'),
        ('internship', '实习/见习'),
        ('other', '其他'),
    ]
    STATUS_CHOICES = [
        ('draft', '草稿'),
        ('active', '履行中'),
        ('expired', '已到期'),
        ('terminated', '已解除'),
        ('void', '作废'),
    ]

    number = models.CharField(max_length=32, verbose_name='合同编号')
    employee = models.ForeignKey(
        'core.Employee',
        on_delete=models.PROTECT,
        related_name='labor_contracts',
        verbose_name='员工',
    )
    contract_type = models.CharField(
        max_length=16, choices=TYPE_CHOICES, default='fixed', verbose_name='合同类型'
    )
    start_date = models.DateField(verbose_name='开始日期')
    end_date = models.DateField(null=True, blank=True, verbose_name='结束日期')
    sign_date = models.DateField(null=True, blank=True, verbose_name='签订日期')
    party_a = models.CharField(max_length=128, blank=True, default='', verbose_name='用人单位')
    position_name = models.CharField(max_length=128, blank=True, default='', verbose_name='岗位名称')
    probation_months = models.PositiveSmallIntegerField(default=0, verbose_name='试用期月数')
    status = models.CharField(
        max_length=16, choices=STATUS_CHOICES, default='draft', db_index=True, verbose_name='状态'
    )
    terminated_at = models.DateField(null=True, blank=True, verbose_name='解除日期')
    terminate_reason = models.CharField(max_length=256, blank=True, default='', verbose_name='解除原因')
    remark = models.CharField(max_length=512, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = 'hr_labor_contract'
        ordering = ('-start_date', '-sys_create_datetime')
        verbose_name = '劳动合同'
        verbose_name_plural = verbose_name
        indexes = [
            models.Index(fields=['employee', 'status'], name='hr_contract_emp_status_idx'),
            models.Index(fields=['end_date', 'status'], name='hr_contract_end_status_idx'),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=['number'],
                condition=models.Q(is_deleted=False),
                name='uniq_hr_labor_contract_number',
            ),
        ]

    @classmethod
    def get_number(cls):
        from core.erp.number_service import next_number

        return next_number(cls, 'LC001')
