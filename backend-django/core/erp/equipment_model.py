# -*- coding: utf-8 -*-
"""S14：设备台账 / 事件 / MES 上报日志"""
from django.db import models

from common.fu_model import RootModel


class Equipment(RootModel):
    """设备台账"""

    STATUS_CHOICES = [
        ('idle', '待机'),
        ('running', '运行'),
        ('down', '故障停机'),
        ('maintenance', '保养'),
        ('retired', '退役'),
    ]

    number = models.CharField(max_length=64, verbose_name='设备编号')
    name = models.CharField(max_length=128, verbose_name='设备名称')
    work_center = models.ForeignKey(
        'core.WorkCenter',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='equipments',
        verbose_name='工作中心',
    )
    line_name = models.CharField(max_length=128, null=True, blank=True, verbose_name='产线')
    status = models.CharField(
        max_length=16, choices=STATUS_CHOICES, default='idle', verbose_name='状态'
    )
    rated_speed = models.DecimalField(
        default=0,
        max_digits=14,
        decimal_places=4,
        verbose_name='额定产能(件/小时)',
        help_text='用于 OEE 性能率；为 0 时性能率标记缺失',
    )
    is_active = models.BooleanField(default=True, verbose_name='启用')
    remark = models.CharField(max_length=256, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = 'erp_equipment'
        ordering = ('number',)
        verbose_name = '设备'
        verbose_name_plural = verbose_name
        indexes = [
            models.Index(fields=['number']),
            models.Index(fields=['status', 'is_active']),
            models.Index(fields=['work_center', 'status']),
        ]
        constraints = [
            models.UniqueConstraint(fields=['number'], name='uniq_erp_equipment_number'),
        ]

    def __str__(self):
        return f'{self.number} {self.name}'

    @classmethod
    def get_number(cls):
        from core.erp.number_service import next_number
        return next_number(cls, 'EQ001')


class OeeRecord(RootModel):
    """设备日 OEE 落库（手工录入 / 按日 upsert；不从事件自动推导）"""

    equipment = models.ForeignKey(
        Equipment,
        on_delete=models.CASCADE,
        related_name='oee_records',
        verbose_name='设备',
    )
    record_date = models.DateField(verbose_name='日期')
    availability = models.DecimalField(
        max_digits=8,
        decimal_places=4,
        null=True,
        blank=True,
        verbose_name='可用率',
        help_text='0~1',
    )
    performance = models.DecimalField(
        max_digits=8,
        decimal_places=4,
        null=True,
        blank=True,
        verbose_name='性能率',
        help_text='0~1',
    )
    quality = models.DecimalField(
        max_digits=8,
        decimal_places=4,
        null=True,
        blank=True,
        verbose_name='良率',
        help_text='0~1',
    )
    remark = models.CharField(max_length=256, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = 'erp_oee_record'
        ordering = ('-record_date', '-sys_create_datetime')
        verbose_name = '设备OEE'
        verbose_name_plural = verbose_name
        indexes = [
            models.Index(fields=['equipment', 'record_date']),
            models.Index(fields=['record_date']),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=['equipment', 'record_date'],
                name='uniq_erp_oee_record_equipment_date',
            ),
        ]

    @property
    def oee(self):
        if self.availability is None or self.performance is None or self.quality is None:
            return None
        from core.erp.money_utils import to_money

        return to_money(
            self.availability * self.performance * self.quality, '0.0001'
        )

    @property
    def data_incomplete(self) -> bool:
        return (
            self.availability is None
            or self.performance is None
            or self.quality is None
        )


class EquipmentEvent(RootModel):
    """设备产量/状态事件（手工或 MES）"""

    EVENT_TYPE_CHOICES = [
        ('status', '状态变更'),
        ('output', '产量上报'),
        ('oee_sample', 'OEE采样'),
    ]
    SOURCE_CHOICES = [
        ('manual', '手工'),
        ('mes', 'MES/IoT'),
    ]

    equipment = models.ForeignKey(
        Equipment, on_delete=models.CASCADE, related_name='events', verbose_name='设备'
    )
    event_type = models.CharField(max_length=16, choices=EVENT_TYPE_CHOICES, verbose_name='事件类型')
    status = models.CharField(
        max_length=16, null=True, blank=True, choices=Equipment.STATUS_CHOICES, verbose_name='设备状态'
    )
    good_qty = models.DecimalField(default=0, max_digits=14, decimal_places=4, verbose_name='合格数量')
    scrap_qty = models.DecimalField(default=0, max_digits=14, decimal_places=4, verbose_name='不良数量')
    run_minutes = models.DecimalField(default=0, max_digits=14, decimal_places=2, verbose_name='运行分钟')
    down_minutes = models.DecimalField(default=0, max_digits=14, decimal_places=2, verbose_name='停机分钟')
    planned_minutes = models.DecimalField(
        default=0, max_digits=14, decimal_places=2, verbose_name='计划分钟'
    )
    event_time = models.DateTimeField(verbose_name='事件时间')
    source = models.CharField(max_length=16, choices=SOURCE_CHOICES, default='manual', verbose_name='来源')
    idempotency_key = models.CharField(
        max_length=128, null=True, blank=True, unique=True, verbose_name='幂等键'
    )
    remark = models.CharField(max_length=256, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = 'erp_equipment_event'
        ordering = ('-event_time',)
        verbose_name = '设备事件'
        verbose_name_plural = verbose_name
        indexes = [
            models.Index(fields=['equipment', 'event_time']),
            models.Index(fields=['event_type', 'event_time']),
        ]
