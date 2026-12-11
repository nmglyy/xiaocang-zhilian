#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Desc: S27 SRM 供应商协同 API — 等级设置、合作状态（冻结/拉黑）
@Ref:  docs/erp-domain-roadmap-2026-11.md §4.3 S27
"""
from datetime import date
from decimal import Decimal
from typing import List, Optional

from django.shortcuts import get_object_or_404
from ninja import Router, Query
from ninja.pagination import paginate
from ninja.schema import Schema
from pydantic import Field

from common.data_scope import apply_data_scope
from common.fu_crud import retrieve
from common.fu_pagination import MyPagination
from common.fu_schema import FuFilters, response_success
from core.erp.base_schema import SupplierSchemaOut
from core.erp.rfq_model import RfqOrder
from core.erp.rfq_service import (
    close_rfq,
    compare_quotes,
    convert_to_purchase_orders,
    create_rfq,
    record_quote,
    send_rfq,
    void_rfq,
)
from core.erp.srm_service import set_coop_status, set_supplier_grade
from core.erp.supplier_score_service import (
    apply_suggested_grades,
    get_supplier_score,
    refresh_supplier_scores,
    score_ranking,
)


class RfqFilters(FuFilters):
    number: Optional[str] = Field(None, q='number__contains', alias='number')
    name: Optional[str] = Field(None, q='name__contains', alias='name')
    status: Optional[str] = Field(None, q='status', alias='status')


class RfqListOut(Schema):
    id: str
    number: str
    name: Optional[str] = None
    status: str
    order_date: date
    converted_po_number: Optional[str] = None
    remark: Optional[str] = None

router = Router()


class SrmGradeIn(Schema):
    grade: str = Field(..., description='供应商等级：A/B/C/D')


class SrmCoopStatusIn(Schema):
    coop_status: str = Field(..., description='合作状态：normal/frozen/blacklist')


@router.post("/srm/supplier/{supplier_id}/grade", response=SupplierSchemaOut, summary="设置供应商等级")
def api_set_supplier_grade(request, supplier_id: str, data: SrmGradeIn):
    """A/B/C/D 分级，记录变更时间与操作人。"""
    return set_supplier_grade(supplier_id, data.grade, operator=request.auth)


@router.post("/srm/supplier/{supplier_id}/coop-status", response=SupplierSchemaOut, summary="设置合作状态")
def api_set_coop_status(request, supplier_id: str, data: SrmCoopStatusIn):
    """冻结/拉黑/恢复正常；冻结与黑名单供应商将被采购下单拦截。"""
    return set_coop_status(supplier_id, data.coop_status, operator=request.auth)


# ==================== S28 RFQ 询比价 ====================


class RfqLineIn(Schema):
    goods_id: str
    unit_id: str
    quantity: float
    due_date: Optional[date] = None
    mrp_suggestion_id: Optional[str] = None
    remark: Optional[str] = None


class RfqCreateIn(Schema):
    name: Optional[str] = None
    expected_date: Optional[date] = None
    remark: Optional[str] = None
    lines: List[RfqLineIn]


class RfqQuoteIn(Schema):
    line_id: str
    supplier_id: str
    price: Decimal
    tax_rate: float = 0
    lead_time_days: Optional[int] = None
    remark: Optional[str] = None


class RfqSelectionIn(Schema):
    line_id: str
    supplier_id: str


class RfqConvertIn(Schema):
    warehouse_id: str
    selections: List[RfqSelectionIn]


@router.post("/srm/rfq", summary="创建询价单")
def api_create_rfq(request, data: RfqCreateIn):
    rfq = create_rfq(
        name=data.name,
        expected_date=data.expected_date,
        remark=data.remark,
        lines=[l.dict() for l in data.lines],
        operator=request.auth,
    )
    return {'id': str(rfq.id), 'number': rfq.number}


@router.get("/srm/rfq", response=List[RfqListOut], summary="询价单列表")
@paginate(MyPagination)
def api_list_rfq(request, filters: RfqFilters = Query(...)):
    qs = retrieve(request, RfqOrder, filters)
    return apply_data_scope(qs, request.auth, 'rfq_order')


@router.get("/srm/rfq/{rfq_id}", summary="询价单详情（行+报价）")
def api_get_rfq(request, rfq_id: str):
    rfq = get_object_or_404(RfqOrder, id=rfq_id)
    return _rfq_detail(rfq)


@router.post("/srm/rfq/{rfq_id}/send", summary="发出询价")
def api_send_rfq(request, rfq_id: str):
    rfq = send_rfq(rfq_id, operator=request.auth)
    return response_success(f"询价单 {rfq.number} 已发出")


@router.post("/srm/rfq/{rfq_id}/quote", summary="登记报价")
def api_record_quote(request, rfq_id: str, data: RfqQuoteIn):
    q = record_quote(
        rfq_id,
        line_id=data.line_id,
        supplier_id=data.supplier_id,
        price=data.price,
        tax_rate=data.tax_rate,
        lead_time_days=data.lead_time_days,
        remark=data.remark,
        operator=request.auth,
    )
    return {
        'id': str(q.id),
        'line_id': str(q.line_id),
        'supplier_id': str(q.supplier_id),
        'price': str(q.price),
        'tax_rate': str(q.tax_rate),
        'lead_time_days': q.lead_time_days,
        'selected': q.selected,
    }


@router.get("/srm/rfq/{rfq_id}/compare", summary="加权比价矩阵")
def api_compare_quotes(request, rfq_id: str):
    return compare_quotes(rfq_id)


@router.post("/srm/rfq/{rfq_id}/convert", summary="转采购订单")
def api_convert_rfq(request, rfq_id: str, data: RfqConvertIn):
    result = convert_to_purchase_orders(
        rfq_id,
        [s.dict() for s in data.selections],
        warehouse_id=data.warehouse_id,
        operator=request.auth,
    )
    return response_success(f"已生成采购订单 {', '.join(result['po_numbers'])}", data=result)


@router.post("/srm/rfq/{rfq_id}/close", summary="关闭询价单")
def api_close_rfq(request, rfq_id: str):
    rfq = close_rfq(rfq_id, operator=request.auth)
    return response_success(f"询价单 {rfq.number} 已关闭")


@router.post("/srm/rfq/{rfq_id}/void", summary="作废询价单")
def api_void_rfq(request, rfq_id: str):
    rfq = void_rfq(rfq_id, operator=request.auth)
    return response_success(f"询价单 {rfq.number} 已作废")


# ==================== S29 供应商绩效 ====================


class ScoreRefreshIn(Schema):
    period: Optional[str] = Field(None, description='期间 YYYY-MM，空则上月')
    supplier_ids: Optional[List[str]] = None


@router.get("/srm/supplier/{supplier_id}/score", summary="供应商近 N 月绩效")
def api_get_supplier_score(request, supplier_id: str, months: int = 3):
    # 与列表接口同形：直接返回业务体（前端 responseReturn=body）
    return get_supplier_score(supplier_id, months=months)


@router.post("/srm/score/refresh", summary="重算供应商绩效快照")
def api_refresh_supplier_scores(request, data: ScoreRefreshIn):
    result = refresh_supplier_scores(
        period=data.period,
        supplier_ids=data.supplier_ids,
        operator=request.auth,
    )
    # 直接返回业务字段，避免 code/data 双层导致前端读不到 refreshed
    return result


@router.get("/srm/score/ranking", summary="供应商绩效排行")
def api_score_ranking(request, period: Optional[str] = None, limit: int = 50):
    return {'items': score_ranking(period, limit=limit)}


class ScoreApplyGradeIn(Schema):
    period: Optional[str] = Field(None, description='期间 YYYY-MM，空则上月')
    supplier_ids: Optional[List[str]] = None
    only_if_changed: bool = True


@router.post("/srm/score/apply-grade", summary="将建议等级回写供应商 grade（S76）")
def api_apply_suggested_grades(request, data: ScoreApplyGradeIn):
    result = apply_suggested_grades(
        period=data.period,
        supplier_ids=data.supplier_ids,
        operator=request.auth,
        only_if_changed=data.only_if_changed,
    )
    return result


def _rfq_detail(rfq: RfqOrder) -> dict:
    lines = []
    for l in rfq.lines.filter(is_deleted=False).select_related('goods', 'unit'):
        lines.append({
            'id': str(l.id),
            'goods_id': str(l.goods_id),
            'goods_name': l.goods.name,
            'unit_id': str(l.unit_id),
            'quantity': str(l.quantity),
            'due_date': str(l.due_date) if l.due_date else None,
            'mrp_suggestion_id': l.mrp_suggestion_id,
            'remark': l.remark,
            'quotes': [
                {
                    'id': str(q.id),
                    'supplier_id': str(q.supplier_id),
                    'supplier_name': q.supplier.name,
                    'price': str(q.price),
                    'tax_rate': str(q.tax_rate),
                    'lead_time_days': q.lead_time_days,
                    'selected': q.selected,
                }
                for q in l.quotes.filter(is_deleted=False).select_related('supplier')
            ],
        })
    return {
        'id': str(rfq.id),
        'number': rfq.number,
        'name': rfq.name,
        'status': rfq.status,
        'status_display': rfq.get_status_display(),
        'order_date': str(rfq.order_date),
        'expected_date': str(rfq.expected_date) if rfq.expected_date else None,
        'converted_po_number': rfq.converted_po_number,
        'remark': rfq.remark,
        'lines': lines,
    }
