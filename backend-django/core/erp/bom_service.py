# -*- coding: utf-8 -*-
"""BOM 增强：替代料校验、多阶展算（防环）"""
from __future__ import annotations

from decimal import Decimal
from typing import Optional

from common.business_exceptions import raise_business_error
from common.error_codes import ErrorCode
from core.erp.manufacture_model import Bom, BomItem, BomSubstitute
from core.erp.money_utils import to_money


def _qty(value) -> Decimal:
    return to_money(value, '0.0001')


def _with_loss(qty_per: Decimal, loss_rate: Decimal) -> Decimal:
    rate = to_money(loss_rate or 0, '0.01')
    return _qty(qty_per * (Decimal('1') + rate / Decimal('100')))


def get_active_bom_for_product(product_id: str, on_date=None) -> Optional[Bom]:
    """S30：统一走生命周期解析（released + 生效期内；开关关闭时退回 is_active）。"""
    from core.erp.bom_lifecycle_service import resolve_bom_for_product

    return resolve_bom_for_product(product_id, on_date=on_date)


def resolve_substitute(
    work_order,
    planned_material_id: str,
    actual_material_id: str | None,
) -> tuple[str, str, Decimal, bool]:
    """
    解析领料实发品号。
    返回 (actual_material_id, actual_unit_id, ratio, is_substitute)。
    """
    planned_material_id = str(planned_material_id)
    if not actual_material_id or str(actual_material_id) == planned_material_id:
        mat_line = work_order.materials.filter(material_id=planned_material_id).select_related('unit').first()
        if not mat_line:
            raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '计划物料不在工单用料中')
        return planned_material_id, str(mat_line.unit_id), Decimal('1'), False

    actual_material_id = str(actual_material_id)
    if not work_order.bom_id:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '工单未关联 BOM，无法使用替代料')

    bom_item = (
        BomItem.objects.filter(bom_id=work_order.bom_id, material_id=planned_material_id)
        .prefetch_related('substitutes')
        .first()
    )
    if not bom_item:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, 'BOM 中无该计划物料，无法替代')

    sub = (
        BomSubstitute.objects.filter(bom_item=bom_item, material_id=actual_material_id)
        .select_related('unit', 'material')
        .first()
    )
    if not sub:
        raise_business_error(
            ErrorCode.COMMON_VALIDATION_ERROR,
            f'物料 {actual_material_id} 不是计划料的登记替代料',
        )
    return actual_material_id, str(sub.unit_id), _qty(sub.ratio or 1), True


def explode_bom(
    bom: Bom,
    *,
    qty: Decimal | float | int = 1,
    max_depth: int = 20,
) -> dict:
    """多阶只读展算，成环时抛业务错误。"""
    root_qty = _qty(qty)
    if root_qty <= 0:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '展算数量必须大于 0')
    if max_depth < 1:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '展算深度无效')

    bom = (
        Bom.objects.filter(id=bom.id)
        .select_related('product')
        .prefetch_related('items__material', 'items__unit', 'items__substitutes__material')
        .first()
    )
    if not bom:
        raise_business_error(ErrorCode.COMMON_NOT_FOUND, 'BOM 不存在', status_code=404)

    def _walk(current: Bom, parent_qty: Decimal, depth: int, path: list[str]) -> list[dict]:
        if depth > max_depth:
            raise_business_error(
                ErrorCode.COMMON_VALIDATION_ERROR,
                f'BOM 展算超过最大深度 {max_depth}',
            )
        product_key = str(current.product_id)
        if product_key in path:
            cycle = ' → '.join(path + [product_key])
            raise_business_error(
                ErrorCode.COMMON_VALIDATION_ERROR,
                f'BOM 结构成环: {cycle}',
            )
        next_path = path + [product_key]
        nodes = []
        items = list(current.items.all())
        for item in items:
            line_qty = _qty(_with_loss(_qty(item.qty_per), _qty(item.loss_rate)) * parent_qty)
            child_bom = get_active_bom_for_product(str(item.material_id))
            substitutes = [
                {
                    'material_id': str(s.material_id),
                    'material_number': getattr(s.material, 'number', None),
                    'material_name': getattr(s.material, 'name', None),
                    'priority': s.priority,
                    'ratio': _qty(s.ratio),
                }
                for s in item.substitutes.all()
            ]
            node = {
                'level': depth,
                'bom_id': str(current.id),
                'bom_number': current.number,
                'bom_version': current.version,
                'material_id': str(item.material_id),
                'material_number': getattr(item.material, 'number', None),
                'material_name': getattr(item.material, 'name', None),
                'unit_id': str(item.unit_id) if item.unit_id else None,
                'unit_name': getattr(item.unit, 'name', None),
                'qty_per': _qty(item.qty_per),
                'loss_rate': _qty(item.loss_rate),
                'quantity': line_qty,
                'has_child_bom': bool(child_bom),
                'substitutes': substitutes,
                'children': [],
            }
            if child_bom:
                node['children'] = _walk(child_bom, line_qty, depth + 1, next_path)
            nodes.append(node)
        return nodes

    return {
        'bom_id': str(bom.id),
        'bom_number': bom.number,
        'version': bom.version,
        'product_id': str(bom.product_id),
        'product_number': getattr(bom.product, 'number', None),
        'product_name': getattr(bom.product, 'name', None),
        'quantity': root_qty,
        'children': _walk(bom, root_qty, 1, []),
    }


def sync_bom_item_substitutes(bom_item: BomItem, substitute_payload: Optional[dict]):
    """P0：每行最多一条主替。substitute_payload=None 表示清空。"""
    BomSubstitute.objects.filter(bom_item=bom_item).delete()
    if not substitute_payload:
        return
    material_id = str(substitute_payload.get('material_id') or '')
    unit_id = str(substitute_payload.get('unit_id') or '')
    if not material_id or not unit_id:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '替代料须指定物料与单位')
    if material_id == str(bom_item.material_id):
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '替代料不能与主料相同')
    if material_id == str(bom_item.bom.product_id):
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '替代料不能与产成品相同')
    BomSubstitute.objects.create(
        bom_item=bom_item,
        material_id=material_id,
        unit_id=unit_id,
        priority=int(substitute_payload.get('priority') or 1),
        ratio=_qty(substitute_payload.get('ratio') or 1),
        remark=substitute_payload.get('remark'),
    )
