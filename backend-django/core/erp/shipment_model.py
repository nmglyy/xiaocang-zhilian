# -*- coding: utf-8 -*-
"""
@Desc: S33 物流轨迹（手工录入先行）——运单 + 轨迹 + 客户回传
@Ref:  docs/erp-domain-roadmap-2026-11.md §8 S33

设计要点：
1. 一张出库单可挂多个运单（部分发货/分箱）；运单手工录入，后续可接承运商 API。
2. 发货通知走 CRM 通知编排（notify_by_intent），intent=oms_shipment，含运单号；
   失败降级由事件总线兜底（EventLog failed 可重放）。
3. 客户回传签收：customer_confirmed_* 字段留痕，不自动改履约汇总（签收≠对账完成）。
"""
from django.db import models

from common.fu_model import RootModel


class Shipment(RootModel):
    """运单"""

    STATUS_CHOICES = [
        ('created', '已录入'),
        ('in_transit', '运输中'),
        ('delivered', '已签收'),
        ('cancelled', '已取消'),
    ]

    number = models.CharField(max_length=64, verbose_name='运单编号')
    sales_out = models.ForeignKey(
        'core.SalesOut',
        on_delete=models.PROTECT,
        related_name='shipments',
        verbose_name='出库单',
    )
    carrier = models.CharField(max_length=64, verbose_name='承运商')
    tracking_no = models.CharField(max_length=64, db_index=True, verbose_name='物流单号')
    ship_date = models.DateField(verbose_name='发货日期')
    receiver = models.CharField(max_length=64, null=True, blank=True, verbose_name='收货人')
    receiver_phone = models.CharField(max_length=32, null=True, blank=True, verbose_name='收货电话')
    status = models.CharField(
        max_length=16, choices=STATUS_CHOICES, default='created', db_index=True, verbose_name='状态'
    )
    notified_at = models.DateTimeField(null=True, blank=True, verbose_name='客户通知时间')
    notify_result = models.JSONField(default=dict, verbose_name='通知结果')
    customer_confirmed_at = models.DateTimeField(null=True, blank=True, verbose_name='客户确认时间')
    customer_confirmed_by = models.CharField(max_length=64, null=True, blank=True, verbose_name='客户确认人')
    remark = models.CharField(max_length=256, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = 'erp_shipment'
        ordering = ('-sys_create_datetime',)
        verbose_name = '运单'
        verbose_name_plural = verbose_name
        indexes = [
            models.Index(fields=['sales_out', 'status'], name='erp_ship_out_st_idx'),
        ]

    @classmethod
    def get_number(cls):
        from core.erp.number_service import next_number
        return next_number(cls, 'SP001')

    def __str__(self):
        return f'{self.number}({self.tracking_no})'


class ShipmentTrace(RootModel):
    """运单轨迹节点（手工录入）"""

    shipment = models.ForeignKey(
        Shipment, on_delete=models.CASCADE, related_name='traces', verbose_name='运单'
    )
    happened_at = models.DateTimeField(verbose_name='发生时间')
    node = models.CharField(max_length=32, verbose_name='节点', help_text='揽收/运输中/到达/签收等')
    detail = models.CharField(max_length=256, null=True, blank=True, verbose_name='详情')
    operator = models.CharField(max_length=64, null=True, blank=True, verbose_name='录入人')

    class Meta:
        db_table = 'erp_shipment_trace'
        ordering = ('happened_at',)
        verbose_name = '运单轨迹'
        verbose_name_plural = verbose_name
        indexes = [
            models.Index(fields=['shipment', 'happened_at'], name='erp_ship_tr_sh_at_idx'),
        ]
