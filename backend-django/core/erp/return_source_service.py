# -*- coding: utf-8 -*-
"""S82 F1：退货来源行绑定与可退余额校验。"""
from __future__ import annotations

from decimal import Decimal
from typing import Iterable, Optional

from django.db.models import Sum

from common.business_exceptions import raise_business_error
from common.error_codes import ErrorCode
from core.erp.money_utils import to_qty
from core.erp.purchase_model import PurchaseIn, PurchaseInItem, PurchaseReturn, PurchaseReturnItem
from core.erp.sales_model import SalesOut, SalesOutItem, SalesReturn, SalesReturnItem

# 占用可退余额的退货状态（含待审，防并发超退）
_ACTIVE_RETURN_STATUSES = ('draft', 'pending', 'approved', 'completed')


def _qty(v) -> Decimal:
    return to_qty(v or 0)


def sales_out_item_returned_qty(
    sales_out_item_id: str,
    *,
    exclude_return_id: Optional[str] = None,
) -> Decimal:
    qs = SalesReturnItem.objects.filter(
        sales_out_item_id=sales_out_item_id,
        is_deleted=False,
        sales_return__is_deleted=False,
        sales_return__status__in=_ACTIVE_RETURN_STATUSES,
    )
    if exclude_return_id:
        qs = qs.exclude(sales_return_id=exclude_return_id)
    return _qty(qs.aggregate(s=Sum('quantity'))['s'] or 0)


def purchase_in_item_returned_qty(
    purchase_in_item_id: str,
    *,
    exclude_return_id: Optional[str] = None,
) -> Decimal:
    qs = PurchaseReturnItem.objects.filter(
        purchase_in_item_id=purchase_in_item_id,
        is_deleted=False,
        purchase_return__is_deleted=False,
        purchase_return__status__in=_ACTIVE_RETURN_STATUSES,
    )
    if exclude_return_id:
        qs = qs.exclude(purchase_return_id=exclude_return_id)
    return _qty(qs.aggregate(s=Sum('quantity'))['s'] or 0)


def remaining_sales_out_item_qty(
    source: SalesOutItem,
    *,
    exclude_return_id: Optional[str] = None,
) -> Decimal:
    return max(_qty(source.quantity) - sales_out_item_returned_qty(str(source.id), exclude_return_id=exclude_return_id), Decimal('0'))


def remaining_purchase_in_item_qty(
    source: PurchaseInItem,
    *,
    exclude_return_id: Optional[str] = None,
) -> Decimal:
    return max(
        _qty(source.quantity) - purchase_in_item_returned_qty(str(source.id), exclude_return_id=exclude_return_id),
        Decimal('0'),
    )


def validate_sales_return_payload(
    *,
    sales_out_id: Optional[str],
    client_id: str,
    orphan_allowed: bool,
    orphan_reason: Optional[str],
    items: Iterable[dict],
    exclude_return_id: Optional[str] = None,
    lock_sources: bool = False,
) -> None:
    """
    有来源出库：每行必须绑定该出库明细，商品/客户一致，数量不超过可退余额。
    无来源：必须显式 orphan_allowed + orphan_reason。
    """
    item_list = list(items or [])
    if not item_list:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '退货明细不能为空')

    if not sales_out_id:
        if not orphan_allowed:
            raise_business_error(
                ErrorCode.COMMON_VALIDATION_ERROR,
                '未关联销售出库单时须勾选无来源例外并填写原因',
            )
        if not (orphan_reason or '').strip():
            raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '无来源退货须填写例外原因')
        for row in item_list:
            if row.get('sales_out_item_id'):
                raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '无来源退货不能填写出库明细关联')
        return

    if orphan_allowed:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '已关联出库单时不能标记无来源例外')

    out_qs = SalesOut.objects.filter(id=sales_out_id, is_deleted=False)
    if lock_sources:
        out_qs = out_qs.select_for_update()
    sales_out = out_qs.first()
    if not sales_out:
        raise_business_error(ErrorCode.COMMON_NOT_FOUND, '销售出库单不存在', status_code=404)
    if sales_out.status not in ('approved', 'completed'):
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '仅已审核/已完成的出库单可退货')
    if str(sales_out.client_id) != str(client_id):
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '退货客户与出库单客户不一致')

    seen_source: set[str] = set()
    for row in item_list:
        source_id = str(row.get('sales_out_item_id') or '').strip()
        if not source_id:
            raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '有来源退货每行须关联出库明细')
        if source_id in seen_source:
            raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '同一出库明细不可在一张退货单中重复')
        seen_source.add(source_id)

        src_qs = SalesOutItem.objects.filter(id=source_id, is_deleted=False)
        if lock_sources:
            src_qs = src_qs.select_for_update()
        source = src_qs.first()
        if not source or str(source.sales_out_id) != str(sales_out_id):
            raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '出库明细不属于所选出库单')
        if str(source.goods_id) != str(row.get('goods_id')):
            raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '退货商品与出库明细商品不一致')
        qty = _qty(row.get('quantity'))
        remain = remaining_sales_out_item_qty(source, exclude_return_id=exclude_return_id)
        if qty > remain:
            raise_business_error(
                ErrorCode.COMMON_VALIDATION_ERROR,
                f'商品可退数量不足：申请 {qty}，剩余 {remain}',
                data={'sales_out_item_id': source_id, 'remaining': str(remain)},
            )


def validate_purchase_return_payload(
    *,
    purchase_in_id: Optional[str],
    supplier_id: str,
    orphan_allowed: bool,
    orphan_reason: Optional[str],
    items: Iterable[dict],
    exclude_return_id: Optional[str] = None,
    lock_sources: bool = False,
) -> None:
    item_list = list(items or [])
    if not item_list:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '退货明细不能为空')

    if not purchase_in_id:
        if not orphan_allowed:
            raise_business_error(
                ErrorCode.COMMON_VALIDATION_ERROR,
                '未关联采购入库单时须勾选无来源例外并填写原因',
            )
        if not (orphan_reason or '').strip():
            raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '无来源退货须填写例外原因')
        for row in item_list:
            if row.get('purchase_in_item_id'):
                raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '无来源退货不能填写入库明细关联')
        return

    if orphan_allowed:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '已关联入库单时不能标记无来源例外')

    in_qs = PurchaseIn.objects.filter(id=purchase_in_id, is_deleted=False)
    if lock_sources:
        in_qs = in_qs.select_for_update()
    purchase_in = in_qs.first()
    if not purchase_in:
        raise_business_error(ErrorCode.COMMON_NOT_FOUND, '采购入库单不存在', status_code=404)
    if purchase_in.status not in ('approved', 'completed'):
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '仅已审核/已完成的入库单可退货')
    if str(purchase_in.supplier_id) != str(supplier_id):
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '退货供应商与入库单供应商不一致')

    seen_source: set[str] = set()
    for row in item_list:
        source_id = str(row.get('purchase_in_item_id') or '').strip()
        if not source_id:
            raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '有来源退货每行须关联入库明细')
        if source_id in seen_source:
            raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '同一入库明细不可在一张退货单中重复')
        seen_source.add(source_id)

        src_qs = PurchaseInItem.objects.filter(id=source_id, is_deleted=False)
        if lock_sources:
            src_qs = src_qs.select_for_update()
        source = src_qs.first()
        if not source or str(source.purchase_in_id) != str(purchase_in_id):
            raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '入库明细不属于所选入库单')
        if str(source.goods_id) != str(row.get('goods_id')):
            raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '退货商品与入库明细商品不一致')
        qty = _qty(row.get('quantity'))
        remain = remaining_purchase_in_item_qty(source, exclude_return_id=exclude_return_id)
        if qty > remain:
            raise_business_error(
                ErrorCode.COMMON_VALIDATION_ERROR,
                f'商品可退数量不足：申请 {qty}，剩余 {remain}',
                data={'purchase_in_item_id': source_id, 'remaining': str(remain)},
            )


def assert_sales_return_approvable(return_instance: SalesReturn) -> None:
    items = [
        {
            'goods_id': str(it.goods_id),
            'quantity': it.quantity,
            'sales_out_item_id': str(it.sales_out_item_id) if it.sales_out_item_id else None,
        }
        for it in return_instance.items.filter(is_deleted=False)
    ]
    validate_sales_return_payload(
        sales_out_id=str(return_instance.sales_out_id) if return_instance.sales_out_id else None,
        client_id=str(return_instance.client_id),
        orphan_allowed=bool(return_instance.orphan_allowed),
        orphan_reason=return_instance.orphan_reason,
        items=items,
        exclude_return_id=str(return_instance.id),
        lock_sources=True,
    )


def assert_purchase_return_approvable(return_instance: PurchaseReturn) -> None:
    items = [
        {
            'goods_id': str(it.goods_id),
            'quantity': it.quantity,
            'purchase_in_item_id': str(it.purchase_in_item_id) if it.purchase_in_item_id else None,
        }
        for it in return_instance.items.filter(is_deleted=False)
    ]
    validate_purchase_return_payload(
        purchase_in_id=str(return_instance.purchase_in_id) if return_instance.purchase_in_id else None,
        supplier_id=str(return_instance.supplier_id),
        orphan_allowed=bool(return_instance.orphan_allowed),
        orphan_reason=return_instance.orphan_reason,
        items=items,
        exclude_return_id=str(return_instance.id),
        lock_sources=True,
    )
