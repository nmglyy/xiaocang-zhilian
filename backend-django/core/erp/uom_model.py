# -*- coding: utf-8 -*-
"""S20：计量单位换算（采购/库存/生产）"""
from django.db import models

from common.fu_model import RootModel


class GoodsUnitConversion(RootModel):
    """
    物料单位换算：from_unit × factor = to_unit（通常 to_unit=库存单位）。
    例：箱→件 factor=12 表示 1 箱 = 12 件。
    """

    goods = models.ForeignKey(
        'core.Goods',
        on_delete=models.CASCADE,
        related_name='unit_conversions',
        verbose_name='物料',
    )
    from_unit = models.ForeignKey(
        'core.GoodsUnit',
        on_delete=models.PROTECT,
        related_name='uom_from_conversions',
        verbose_name='源单位',
    )
    to_unit = models.ForeignKey(
        'core.GoodsUnit',
        on_delete=models.PROTECT,
        related_name='uom_to_conversions',
        verbose_name='目标单位（多为库存单位）',
    )
    factor = models.DecimalField(
        max_digits=18,
        decimal_places=6,
        verbose_name='换算率',
        help_text='1 源单位 = factor 目标单位',
    )
    is_active = models.BooleanField(default=True, verbose_name='启用')
    remark = models.CharField(max_length=256, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = 'erp_goods_unit_conversion'
        ordering = ('goods_id', 'from_unit_id')
        verbose_name = '单位换算'
        verbose_name_plural = verbose_name
        constraints = [
            models.UniqueConstraint(
                fields=['goods', 'from_unit', 'to_unit'],
                name='uniq_erp_goods_uom_from_to',
            ),
        ]
        indexes = [models.Index(fields=['goods', 'is_active'])]
