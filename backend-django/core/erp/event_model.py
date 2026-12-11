# -*- coding: utf-8 -*-
"""S32 事件总线 EventLog：完工/出库等业务事件留痕、失败降级、可补发。"""
from django.db import models

from common.fu_model import RootModel


class EventLog(RootModel):
    """业务事件日志（一等能力）。

    publish() 先写 pending 再分发 handler：handler 异常只记 failed 不阻塞主流程；
    failed 事件可 replay 重试，供对账与补发。
    """

    STATUS_CHOICES = [
        ('pending', '待处理'),
        ('done', '已完成'),
        ('failed', '失败'),
    ]

    event_type = models.CharField(max_length=64, db_index=True, verbose_name='事件类型')
    payload = models.JSONField(default=dict, verbose_name='事件载荷')
    status = models.CharField(
        max_length=16, choices=STATUS_CHOICES, default='pending', db_index=True, verbose_name='状态'
    )
    handlers_result = models.JSONField(default=list, verbose_name='处理器执行结果')
    error = models.CharField(max_length=512, null=True, blank=True, verbose_name='失败原因')
    replay_count = models.PositiveIntegerField(default=0, verbose_name='重放次数')

    class Meta:
        db_table = 'erp_event_log'
        ordering = ('-sys_create_datetime',)
        verbose_name = '业务事件日志'
        verbose_name_plural = verbose_name
        indexes = [
            models.Index(fields=['event_type', 'status'], name='erp_event_type_st_idx'),
        ]

    def __str__(self):
        return f'{self.event_type}#{self.pk} {self.status}'
