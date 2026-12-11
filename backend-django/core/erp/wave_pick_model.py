# -*- coding: utf-8 -*-
"""S63：波次拣货（Wave Pick）。

把一批未审核的销售出库单合并成一个拣货任务：按商品汇总需求、按 FEFO
给出批次分配建议，拣货员照单作业。**零侵入**——波次不碰库存：
扣库存仍然只发生在销售出库单 `approved`（`apply_outbound_line`），
波次只是作业指引 + 进度记录。这样拣货节奏与财务审核解耦，
波次做错任何事都不会污染库存与流水。
"""
from django.db import models

from common.fu_model import RootModel


class WavePick(RootModel):
    """波次拣货单"""

    STATUS_CHOICES = [
        ('draft', '草稿'),
        ('released', '已释放'),
        ('completed', '已完成'),
        ('cancelled', '已取消'),
    ]
    # 只有未完结的波次占用出库单：cancelled/completed 之后单据可以进别的波次
    ACTIVE_STATUSES = ('draft', 'released')

    number = models.CharField(max_length=64, verbose_name='波次编号')
    warehouse = models.ForeignKey(
        to='core.Warehouse',
        on_delete=models.PROTECT,
        related_name='wave_picks',
        verbose_name='仓库',
    )
    status = models.CharField(
        max_length=16, choices=STATUS_CHOICES, default='draft', verbose_name='波次状态'
    )
    order_count = models.IntegerField(default=0, verbose_name='出库单数')
    remark = models.CharField(max_length=512, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = 'wave_pick'
        ordering = ('-sys_create_datetime',)
        verbose_name = '波次拣货单'
        verbose_name_plural = verbose_name
        indexes = [
            models.Index(fields=['number', 'status']),
        ]

    def __str__(self):
        return f'{self.number} ({self.get_status_display()})'

    @classmethod
    def get_number(cls):
        from core.erp.number_service import next_number

        return next_number(cls, 'WAVE001')


class WavePickOrder(RootModel):
    """波次成员：一张销售出库单在波次里的占位"""

    wave = models.ForeignKey(
        to='core.WavePick',
        on_delete=models.CASCADE,
        related_name='orders',
        verbose_name='波次',
    )
    sales_out = models.ForeignKey(
        to='core.SalesOut',
        on_delete=models.PROTECT,
        related_name='wave_orders',
        verbose_name='销售出库单',
    )

    class Meta:
        db_table = 'wave_pick_order'
        verbose_name = '波次成员'
        verbose_name_plural = verbose_name
        unique_together = [('wave', 'sales_out')]


class WavePickLine(RootModel):
    """拣货行：按商品汇总的实物作业行（拣货员看的是它，不是单据明细）"""

    wave = models.ForeignKey(
        to='core.WavePick',
        on_delete=models.CASCADE,
        related_name='lines',
        verbose_name='波次',
    )
    goods = models.ForeignKey(
        to='core.Goods',
        on_delete=models.PROTECT,
        related_name='wave_lines',
        verbose_name='商品',
    )
    quantity = models.DecimalField(
        max_digits=12, decimal_places=4, default=0, verbose_name='需求数量'
    )
    picked_quantity = models.DecimalField(
        max_digits=12, decimal_places=4, default=0, verbose_name='实拣数量'
    )
    picked = models.BooleanField(default=False, verbose_name='已拣')
    # FEFO 分配建议：[{batch_id, batch_number, quantity, expiration_date}]
    batch_suggestions = models.JSONField(default=list, blank=True, verbose_name='批次建议')

    class Meta:
        db_table = 'wave_pick_line'
        verbose_name = '波次拣货行'
        verbose_name_plural = verbose_name
        unique_together = [('wave', 'goods')]
