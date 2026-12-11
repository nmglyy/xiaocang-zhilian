# -*- coding: utf-8 -*-
"""S13：排程运行记录"""
from django.db import models

from common.fu_model import RootModel


class ScheduleRun(RootModel):
    """负荷粗排运行记录"""

    MODE_CHOICES = [
        ('forward', '正排'),
        ('backward', '倒排'),
        ('insert', '插单重排'),
    ]
    STATUS_CHOICES = [
        ('completed', '完成'),
        ('partial', '部分成功'),
        ('failed', '失败'),
    ]

    number = models.CharField(max_length=64, verbose_name='运行编号')
    mode = models.CharField(max_length=16, choices=MODE_CHOICES, verbose_name='排程模式')
    status = models.CharField(max_length=16, choices=STATUS_CHOICES, default='completed', verbose_name='状态')
    start_date = models.DateField(null=True, blank=True, verbose_name='排程起点/交期')
    work_order_count = models.PositiveIntegerField(default=0, verbose_name='工单数')
    op_count = models.PositiveIntegerField(default=0, verbose_name='工序数')
    delayed_count = models.PositiveIntegerField(default=0, verbose_name='延期/冲突数')
    earliest_feasible_date = models.DateField(
        null=True, blank=True, verbose_name='最早可行交期'
    )
    message = models.CharField(max_length=512, null=True, blank=True, verbose_name='摘要')
    detail_json = models.TextField(null=True, blank=True, verbose_name='明细JSON')

    class Meta:
        db_table = 'erp_schedule_run'
        ordering = ('-sys_create_datetime',)
        verbose_name = '排程运行'
        verbose_name_plural = verbose_name

    @classmethod
    def get_number(cls):
        from core.erp.number_service import next_number
        return next_number(cls, 'SCH001')
