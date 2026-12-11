# -*- coding: utf-8 -*-
"""S40：库存对账快照 —— 让差异有历史，能回答「在收敛还是扩大」。"""
from django.db import models

from common.fu_model import RootModel


class InventoryReconcileSnapshot(RootModel):
    """一次对账结果的留痕（只记录汇总，明细不入库，避免快照表膨胀）。"""

    SCOPE_CHOICES = [
        ('location', '库位对账'),
        ('batch', '批次对账'),
    ]

    scope = models.CharField(
        max_length=16, choices=SCOPE_CHOICES, db_index=True, verbose_name='对账口径'
    )
    warehouse = models.ForeignKey(
        to='core.Warehouse',
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='reconcile_snapshots',
        verbose_name='仓库',
    )
    total_rows = models.IntegerField(default=0, verbose_name='核对行数')
    diff_rows = models.IntegerField(default=0, verbose_name='差异行数')
    positive_total = models.DecimalField(
        max_digits=18, decimal_places=4, default=0, verbose_name='正向差异合计'
    )
    negative_total = models.DecimalField(
        max_digits=18, decimal_places=4, default=0, verbose_name='负向差异合计'
    )
    negative_location_count = models.IntegerField(default=0, verbose_name='负库存库位数')
    metrics = models.JSONField(default=dict, blank=True, verbose_name='指标快照')
    note = models.CharField(max_length=255, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = 'erp_inventory_reconcile_snapshot'
        ordering = ('-sys_create_datetime',)
        verbose_name = '库存对账快照'
        verbose_name_plural = verbose_name
        indexes = [
            # 显式命名，避免 autodetector 生成的名字与迁移文件漂移
            models.Index(fields=['scope', 'warehouse'], name='erp_recon_scope_wh_idx'),
        ]

    def __str__(self):
        return f'{self.get_scope_display()}·{self.sys_create_datetime:%Y-%m-%d %H:%M}'
