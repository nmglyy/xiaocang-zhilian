# -*- coding: utf-8 -*-
"""单位换算服务"""
from __future__ import annotations

from decimal import Decimal

from common.business_exceptions import raise_business_error
from common.error_codes import ErrorCode
from core.erp.goods_model import Goods
from core.erp.money_utils import to_money
from core.erp.uom_model import GoodsUnitConversion


def _qty(v) -> Decimal:
    return to_money(v or 0, '0.0001')


def convert_to_stock_qty(
    goods_id: str,
    quantity,
    from_unit_id: str | None,
) -> Decimal:
    """
    将数量换算为库存单位（Goods.unit）。
    同源单位或未指定源单位 → 原样返回。
    """
    qty = _qty(quantity)
    if qty == 0:
        return qty
    goods = Goods.objects.filter(id=goods_id).first()
    if not goods:
        raise_business_error(ErrorCode.COMMON_NOT_FOUND, '物料不存在', status_code=404)
    stock_unit_id = str(goods.unit_id) if goods.unit_id else None
    if not from_unit_id or not stock_unit_id or str(from_unit_id) == stock_unit_id:
        return qty

    conv = (
        GoodsUnitConversion.objects.filter(
            goods_id=goods_id,
            from_unit_id=from_unit_id,
            to_unit_id=stock_unit_id,
            is_active=True,
            is_deleted=False,
        )
        .first()
    )
    if conv:
        return _qty(qty * _qty(conv.factor))

    # 尝试反向：to→from 则除以 factor
    rev = (
        GoodsUnitConversion.objects.filter(
            goods_id=goods_id,
            from_unit_id=stock_unit_id,
            to_unit_id=from_unit_id,
            is_active=True,
            is_deleted=False,
        )
        .first()
    )
    if rev and _qty(rev.factor) > 0:
        return _qty(qty / _qty(rev.factor))

    raise_business_error(
        ErrorCode.COMMON_VALIDATION_ERROR,
        f'物料未配置单位换算：{from_unit_id} → 库存单位',
    )


def to_stock_unit_qty(
    goods_id: str,
    quantity,
    from_unit_id: str | None,
    *,
    strict: bool = False,
) -> tuple[Decimal, str | None]:
    """
    换算为库存单位数量，并返回 (qty, stock_unit_id)。
    strict=False 且无换算配置时保持原数量/单位（兼容旧数据）。
    """
    goods = Goods.objects.filter(id=goods_id).only('unit_id').first()
    stock_unit_id = str(goods.unit_id) if goods and goods.unit_id else None
    if not from_unit_id or not stock_unit_id or str(from_unit_id) == stock_unit_id:
        return _qty(quantity), stock_unit_id or from_unit_id
    try:
        return convert_to_stock_qty(goods_id, quantity, from_unit_id), stock_unit_id
    except Exception:
        if strict:
            raise
        return _qty(quantity), from_unit_id


def convert_qty(
    goods_id: str,
    quantity,
    *,
    from_unit_id: str,
    to_unit_id: str,
) -> Decimal:
    qty = _qty(quantity)
    if str(from_unit_id) == str(to_unit_id):
        return qty
    conv = GoodsUnitConversion.objects.filter(
        goods_id=goods_id,
        from_unit_id=from_unit_id,
        to_unit_id=to_unit_id,
        is_active=True,
        is_deleted=False,
    ).first()
    if conv:
        return _qty(qty * _qty(conv.factor))
    rev = GoodsUnitConversion.objects.filter(
        goods_id=goods_id,
        from_unit_id=to_unit_id,
        to_unit_id=from_unit_id,
        is_active=True,
        is_deleted=False,
    ).first()
    if rev and _qty(rev.factor) > 0:
        return _qty(qty / _qty(rev.factor))
    raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '未找到单位换算关系')
