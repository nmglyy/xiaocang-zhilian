# -*- coding: utf-8 -*-
"""单位换算 API"""
from decimal import Decimal
from typing import Optional

from django.shortcuts import get_object_or_404
from ninja import Router, Schema

from common.fu_schema import response_success
from core.erp.uom_model import GoodsUnitConversion
from core.erp.uom_service import convert_qty, convert_to_stock_qty

router = Router()


class UomIn(Schema):
    goods_id: str
    from_unit_id: str
    to_unit_id: str
    factor: Decimal
    is_active: bool = True
    remark: Optional[str] = None


class ConvertIn(Schema):
    goods_id: str
    quantity: Decimal
    from_unit_id: str
    to_unit_id: Optional[str] = None


def _out(obj: GoodsUnitConversion) -> dict:
    return {
        'id': str(obj.id),
        'goods_id': str(obj.goods_id),
        'goods_number': obj.goods.number if obj.goods_id else None,
        'goods_name': obj.goods.name if obj.goods_id else None,
        'from_unit_id': str(obj.from_unit_id),
        'from_unit_name': obj.from_unit.name if obj.from_unit_id else None,
        'to_unit_id': str(obj.to_unit_id),
        'to_unit_name': obj.to_unit.name if obj.to_unit_id else None,
        'factor': obj.factor,
        'is_active': obj.is_active,
        'remark': obj.remark,
    }


@router.get('/uom-conversion', summary='单位换算列表')
def api_list_uom(request, goods_id: Optional[str] = None):
    qs = GoodsUnitConversion.objects.filter(is_deleted=False).select_related(
        'goods', 'from_unit', 'to_unit'
    )
    if goods_id:
        qs = qs.filter(goods_id=goods_id)
    return [_out(o) for o in qs.order_by('goods__number')]


@router.post('/uom-conversion', summary='创建单位换算')
def api_create_uom(request, data: UomIn):
    if data.factor <= 0:
        from common.business_exceptions import raise_business_error
        from common.error_codes import ErrorCode

        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '换算率必须大于 0')
    obj = GoodsUnitConversion(
        goods_id=data.goods_id,
        from_unit_id=data.from_unit_id,
        to_unit_id=data.to_unit_id,
        factor=data.factor,
        is_active=data.is_active,
        remark=data.remark,
    )
    obj.sys_creator = request.auth
    obj.save()
    return _out(
        GoodsUnitConversion.objects.select_related('goods', 'from_unit', 'to_unit').get(
            id=obj.id
        )
    )


@router.post('/uom-conversion/convert', summary='试算单位换算')
def api_convert_uom(request, data: ConvertIn):
    if data.to_unit_id:
        qty = convert_qty(
            data.goods_id,
            data.quantity,
            from_unit_id=data.from_unit_id,
            to_unit_id=data.to_unit_id,
        )
    else:
        qty = convert_to_stock_qty(data.goods_id, data.quantity, data.from_unit_id)
    return {'quantity': qty}


@router.put('/uom-conversion/{conv_id}', summary='更新单位换算')
def api_update_uom(request, conv_id: str, data: UomIn):
    obj = get_object_or_404(GoodsUnitConversion, id=conv_id, is_deleted=False)
    obj.goods_id = data.goods_id
    obj.from_unit_id = data.from_unit_id
    obj.to_unit_id = data.to_unit_id
    obj.factor = data.factor
    obj.is_active = data.is_active
    obj.remark = data.remark
    obj.save()
    return _out(
        GoodsUnitConversion.objects.select_related('goods', 'from_unit', 'to_unit').get(
            id=obj.id
        )
    )


@router.delete('/uom-conversion/{conv_id}', summary='删除单位换算')
def api_delete_uom(request, conv_id: str):
    obj = get_object_or_404(GoodsUnitConversion, id=conv_id, is_deleted=False)
    obj.is_deleted = True
    obj.save(update_fields=['is_deleted', 'sys_update_datetime'])
    return response_success()
