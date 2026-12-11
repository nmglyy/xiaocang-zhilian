# -*- coding: utf-8 -*-
"""
@Desc: S28 RFQ 询比价服务 — 圈选物料 → 多家报价 → 加权比价 → 转采购订单
@Ref:  docs/erp-domain-roadmap-2026-11.md §4.3
"""
from datetime import date
from decimal import Decimal

from django.db import transaction

from common.business_exceptions import raise_business_error
from common.error_codes import ErrorCode
from core.erp.money_utils import calc_line_amounts
from core.erp.base_model import Supplier
from core.erp.purchase_model import PurchaseOrder, PurchaseOrderItem
from core.erp.rfq_model import RfqLine, RfqOrder, RfqQuoteLine
from core.erp.srm_service import assert_supplier_purchasable

# 比价权重：价格 / 交期 / 供应商等级（S27 grade 充当绩效代理指标，S24 绩效落地后可替换）
W_PRICE = Decimal('0.6')
W_LEAD = Decimal('0.2')
W_GRADE = Decimal('0.2')
GRADE_SCORE = {'A': Decimal('100'), 'B': Decimal('80'), 'C': Decimal('60'), 'D': Decimal('40')}

QUOTABLE_STATUSES = ('sent', 'quoted')
CONVERTIBLE_STATUSES = ('sent', 'quoted')


def _get_rfq(rfq_id) -> RfqOrder:
    rfq = RfqOrder.objects.filter(id=rfq_id, is_deleted=False).first()
    if not rfq:
        raise_business_error(ErrorCode.ERP_DOCUMENT_NOT_FOUND, '询价单不存在', status_code=404)
    return rfq


@transaction.atomic
def create_rfq(
    *,
    name=None,
    expected_date=None,
    remark=None,
    lines=None,
    operator=None,
) -> RfqOrder:
    """创建询价单。lines: [{goods_id, unit_id, quantity, due_date?, remark?}]"""
    if not lines:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '询价单至少一行物料')
    rfq = RfqOrder(
        number=RfqOrder.get_number(),
        name=name,
        order_date=date.today(),
        expected_date=expected_date,
        status='draft',
        remark=remark,
    )
    if operator is not None:
        rfq.sys_creator = operator
    rfq.save()
    for item in lines:
        RfqLine.objects.create(
            rfq=rfq,
            goods_id=item['goods_id'],
            unit_id=item['unit_id'],
            quantity=Decimal(str(item['quantity'])),
            due_date=item.get('due_date'),
            mrp_suggestion_id=item.get('mrp_suggestion_id'),
            remark=item.get('remark'),
        )
    return rfq


@transaction.atomic
def send_rfq(rfq_id, operator=None) -> RfqOrder:
    """发出询价：draft → sent。"""
    rfq = _get_rfq(rfq_id)
    if rfq.status != 'draft':
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '只有草稿状态的询价单可以发出')
    rfq.status = 'sent'
    if operator is not None:
        rfq.sys_modifier = operator
    rfq.save(update_fields=['status', 'sys_modifier', 'sys_update_datetime'])
    return rfq


@transaction.atomic
def record_quote(
    rfq_id,
    *,
    line_id,
    supplier_id,
    price,
    tax_rate=0,
    lead_time_days=None,
    remark=None,
    operator=None,
) -> RfqQuoteLine:
    """登记/覆盖报价（同询价行同一供应商覆盖式更新）。

    黑名单/冻结/未激活供应商不可报价——复用 S27 准入校验。
    """
    rfq = _get_rfq(rfq_id)
    if rfq.status not in QUOTABLE_STATUSES:
        raise_business_error(
            ErrorCode.COMMON_VALIDATION_ERROR,
            f'询价单当前状态[{rfq.get_status_display()}]不可录入报价',
        )
    line = RfqLine.objects.filter(id=line_id, rfq=rfq, is_deleted=False).first()
    if not line:
        raise_business_error(ErrorCode.ERP_DOCUMENT_NOT_FOUND, '询价行不存在', status_code=404)
    assert_supplier_purchasable(supplier_id)

    price = Decimal(str(price))
    if price <= 0:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '报价单价必须大于 0')

    quote = RfqQuoteLine.objects.filter(line=line, supplier_id=supplier_id, is_deleted=False).first()
    if quote:
        quote.price = price
        quote.tax_rate = Decimal(str(tax_rate or 0))
        quote.lead_time_days = lead_time_days
        quote.remark = remark
        if operator is not None:
            quote.sys_modifier = operator
        quote.save(
            update_fields=[
                'price', 'tax_rate', 'lead_time_days', 'remark',
                'sys_modifier', 'sys_update_datetime',
            ]
        )
    else:
        quote = RfqQuoteLine.objects.create(
            rfq=rfq,
            line=line,
            supplier_id=supplier_id,
            price=price,
            tax_rate=Decimal(str(tax_rate or 0)),
            lead_time_days=lead_time_days,
            remark=remark,
        )
        if operator is not None:
            quote.sys_creator = operator
            quote.save(update_fields=['sys_creator'])
    if rfq.status == 'sent':
        rfq.status = 'quoted'
        rfq.save(update_fields=['status', 'sys_update_datetime'])
    return quote


def compare_quotes(rfq_id, *, w_price=W_PRICE, w_lead=W_LEAD, w_grade=W_GRADE) -> dict:
    """比价矩阵：每行供应商报价 + 加权总分（分数高者优先）。

    价格分 = 最低价 / 本报价 × 100；交期分 = 最短交期 / 本交期 × 100（缺交期记 50）；
    等级分按 S27 grade（未评级记 50）。
    """
    rfq = _get_rfq(rfq_id)
    lines_out = []
    for line in rfq.lines.filter(is_deleted=False):
        quotes = list(line.quotes.filter(is_deleted=False).select_related('supplier'))
        prices = [q.price for q in quotes] or [Decimal('1')]
        min_price = min(prices)
        leads = [q.lead_time_days for q in quotes if q.lead_time_days]
        min_lead = min(leads) if leads else None
        rows = []
        for q in quotes:
            price_score = min_price / q.price * Decimal('100') if q.price else Decimal('0')
            if q.lead_time_days and min_lead:
                lead_score = Decimal(min_lead) / Decimal(q.lead_time_days) * Decimal('100')
            else:
                lead_score = Decimal('50')
            grade_score = GRADE_SCORE.get(q.supplier.grade, Decimal('50'))
            total = (
                w_price * price_score + w_lead * lead_score + w_grade * grade_score
            ) / (w_price + w_lead + w_grade)
            rows.append({
                'quote_id': str(q.id),
                'supplier_id': str(q.supplier_id),
                'supplier_name': q.supplier.name,
                'supplier_grade': q.supplier.grade,
                'price': str(q.price),
                'tax_rate': str(q.tax_rate),
                'lead_time_days': q.lead_time_days,
                'selected': q.selected,
                'score': round(float(total), 2),
                'price_score': round(float(price_score), 2),
                'lead_score': round(float(lead_score), 2),
                'grade_score': float(grade_score),
            })
        rows.sort(key=lambda r: -r['score'])
        lines_out.append({
            'line_id': str(line.id),
            'goods_id': str(line.goods_id),
            'quantity': str(line.quantity),
            'due_date': str(line.due_date) if line.due_date else None,
            'quotes': rows,
        })
    return {
        'rfq_id': str(rfq.id),
        'rfq_number': rfq.number,
        'rfq_status': rfq.status,
        'weights': {'price': float(w_price), 'lead': float(w_lead), 'grade': float(w_grade)},
        'lines': lines_out,
    }


@transaction.atomic
def convert_to_purchase_orders(rfq_id, selections, *, warehouse_id, operator=None) -> dict:
    """按选中报价生成采购订单（每供应商一张），关单并回写 MRP 建议。

    selections: [{line_id, supplier_id}] — 每行一个中选供应商。
    """
    rfq = _get_rfq(rfq_id)
    if rfq.status not in CONVERTIBLE_STATUSES:
        raise_business_error(
            ErrorCode.COMMON_VALIDATION_ERROR,
            f'询价单当前状态[{rfq.get_status_display()}]不可转采购订单',
        )
    if not selections:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '请至少选择一个中选报价')

    line_map = {str(l.id): l for l in rfq.lines.filter(is_deleted=False)}
    quote_map = {}
    for q in RfqQuoteLine.objects.filter(
        rfq=rfq, is_deleted=False, selected=False
    ).select_related('supplier'):
        quote_map[(str(q.line_id), str(q.supplier_id))] = q

    by_supplier: dict[str, list] = {}
    for sel in selections:
        line = line_map.get(str(sel['line_id']))
        if not line:
            raise_business_error(ErrorCode.ERP_DOCUMENT_NOT_FOUND, '询价行不存在', status_code=404)
        quote = quote_map.get((str(sel['line_id']), str(sel['supplier_id'])))
        if not quote:
            raise_business_error(
                ErrorCode.COMMON_VALIDATION_ERROR, '该行没有对应的供应商报价'
            )
        assert_supplier_purchasable(str(sel['supplier_id']))
        by_supplier.setdefault(str(sel['supplier_id']), []).append((line, quote))

    order_date = date.today()
    po_numbers = []
    for supplier_id, pairs in by_supplier.items():
        po = PurchaseOrder(
            number=PurchaseOrder.get_number(),
            supplier_id=supplier_id,
            warehouse_id=warehouse_id,
            order_date=order_date,
            status='draft',
            remark=f'RFQ转采购 {rfq.number}',
        )
        if operator is not None:
            po.sys_creator = operator
        po.save()
        total = Decimal('0')
        for line, quote in pairs:
            item = PurchaseOrderItem(
                purchase_order=po,
                goods_id=line.goods_id,
                unit_id=line.unit_id,
                quantity=line.quantity,
                price=quote.price,
                tax_rate=quote.tax_rate,
            )
            item.discount_amount, item.tax_amount, item.total_amount = calc_line_amounts(
                item.price, item.quantity, 0, item.tax_rate,
            )
            item.save()
            total += item.total_amount
            quote.selected = True
            if operator is not None:
                quote.sys_modifier = operator
            quote.save(update_fields=['selected', 'sys_modifier', 'sys_update_datetime'])
            if line.mrp_suggestion_id:
                _release_suggestion(line.mrp_suggestion_id, po, operator)
        po.total_amount = total
        po.save(update_fields=['total_amount', 'sys_update_datetime'])
        po_numbers.append(po.number)

    rfq.status = 'closed'
    rfq.converted_po_number = '; '.join(po_numbers)
    if operator is not None:
        rfq.sys_modifier = operator
    rfq.save(update_fields=['status', 'converted_po_number', 'sys_modifier', 'sys_update_datetime'])
    return {'po_numbers': po_numbers, 'rfq_number': rfq.number}


def _release_suggestion(suggestion_id, po: PurchaseOrder, operator=None) -> None:
    from core.erp.mrp_model import MrpSuggestion

    sug = MrpSuggestion.objects.filter(id=suggestion_id, status='open').first()
    if not sug:
        return
    sug.status = 'released'
    sug.released_doc_type = 'purchase_order'
    sug.released_doc_id = str(po.id)
    sug.released_doc_number = po.number
    sug.save(
        update_fields=[
            'status', 'released_doc_type', 'released_doc_id',
            'released_doc_number', 'sys_update_datetime',
        ]
    )


@transaction.atomic
def close_rfq(rfq_id, operator=None) -> RfqOrder:
    """关单：sent/quoted → closed（未转单直接关闭）。"""
    rfq = _get_rfq(rfq_id)
    if rfq.status not in QUOTABLE_STATUSES:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '只有已发出/已报价的询价单可以关闭')
    rfq.status = 'closed'
    if operator is not None:
        rfq.sys_modifier = operator
    rfq.save(update_fields=['status', 'sys_modifier', 'sys_update_datetime'])
    return rfq


@transaction.atomic
def void_rfq(rfq_id, operator=None) -> RfqOrder:
    """作废：非 closed 状态均可作废。"""
    rfq = _get_rfq(rfq_id)
    if rfq.status == 'closed':
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '已关闭的询价单不可作废')
    rfq.status = 'void'
    if operator is not None:
        rfq.sys_modifier = operator
    rfq.save(update_fields=['status', 'sys_modifier', 'sys_update_datetime'])
    return rfq
