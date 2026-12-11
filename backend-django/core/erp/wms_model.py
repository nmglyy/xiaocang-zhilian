# -*- coding: utf-8 -*-
"""
@Desc: S34 WMS 库位档案 + 库位库存维度（先档案/存量，后波次）
@Ref:  docs/erp-domain-roadmap-2026-11.md §8 S34

设计要点：
1. 主 `Inventory`（仓级唯一行）不动——成本、履约、MRP 口径零风险；
   库位维度走 `StockLocationQty` 明细表，与主库存通过 create_flow 单一入口保持一致。
2. `StockFlow` 加可选 location，不指定库位的行为完全等价（存量单据/采购销售等二期再透传）。
3. 库位数量允许为负？不允许：出库校验库位存量不足时降级为仅记流水（不阻断主流程），
   因为库位明细是辅助维度，不作为库存权威来源。
"""
from django.db import models

from common.fu_model import RootModel


class StorageLocation(RootModel):
    """库位档案"""

    TYPE_CHOICES = [
        ('storage', '存储位'),
        ('picking', '拣货位'),
        ('staging', '暂存位'),
        ('defective', '不良品位'),
    ]

    warehouse = models.ForeignKey(
        'core.Warehouse', on_delete=models.CASCADE, related_name='locations', verbose_name='仓库'
    )
    code = models.CharField(max_length=64, verbose_name='库位编码', help_text='仓内唯一，如 A-01-01')
    name = models.CharField(max_length=64, null=True, blank=True, verbose_name='库位名称')
    location_type = models.CharField(
        max_length=16, choices=TYPE_CHOICES, default='storage', verbose_name='库位类型'
    )
    is_active = models.BooleanField(default=True, verbose_name='启用')
    remark = models.CharField(max_length=256, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = 'erp_storage_location'
        ordering = ('warehouse', 'code')
        verbose_name = '库位'
        verbose_name_plural = verbose_name
        unique_together = [('warehouse', 'code')]

    def __str__(self):
        return f'{self.warehouse_id}:{self.code}'


class StockLocationQty(RootModel):
    """库位库存（按 仓库+商品+库位 聚合的存量明细，辅助维度）"""

    warehouse = models.ForeignKey(
        'core.Warehouse', on_delete=models.CASCADE, related_name='location_qtys', verbose_name='仓库'
    )
    goods = models.ForeignKey(
        'core.Goods', on_delete=models.CASCADE, related_name='location_qtys', verbose_name='商品'
    )
    location = models.ForeignKey(
        StorageLocation, on_delete=models.CASCADE, related_name='qtys', verbose_name='库位'
    )
    quantity = models.DecimalField(default=0, max_digits=14, decimal_places=4, verbose_name='库位数量')

    class Meta:
        db_table = 'erp_stock_location_qty'
        ordering = ('warehouse', 'location', 'goods')
        verbose_name = '库位库存'
        verbose_name_plural = verbose_name
        unique_together = [('warehouse', 'goods', 'location')]
        indexes = [
            models.Index(fields=['warehouse', 'goods'], name='erp_slq_wh_goods_idx'),
        ]
