# -*- coding: utf-8 -*-
"""
往来核销服务（FIN-P1-01）

提供核销记录的写入、查询与自动核销的「分配方案」计算。
注意：业务单据上的 paid_amount / received_amount 仍是余额口径的唯一来源，
本模块的分配方案由 settle_service 负责落库，避免两处各自改金额导致对不上账。
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Optional

from django.db import transaction
from django.utils import timezone

from core.erp.finance_audit_service import record as audit
from core.erp.money_utils import to_money
from core.erp.writeoff_model import WriteOff

# 未结单据查询配置：(target_type, model, 日期字段, 已结字段)
UNSETTLEABLE_STATUSES = ('draft', 'pending', 'cancelled')


def _as_money(value) -> Decimal:
    return Decimal(str(value or 0))


def _fallback_operator(doc) -> str:
    """
    无 request 时（工作流改状态、POS 同步等内部调用）从单据的修改人/创建人取操作人，
    避免审计日志出现空操作人。
    """
    user = getattr(doc, 'sys_modifier', None) or getattr(doc, 'sys_creator', None)
    if user is None:
        return ''
    return getattr(user, 'name', '') or getattr(user, 'username', '') or ''


def _target_specs(direction: str):
    """贸易一体：仅出库/入库作为未结主单据。"""
    from core.erp.purchase_model import PurchaseIn
    from core.erp.sales_model import SalesOut

    if direction == 'receivable':
        return [
            ('sales_out', SalesOut, 'out_date', 'received_amount', 'client_id'),
        ]
    return [
        ('purchase_in', PurchaseIn, 'in_date', 'paid_amount', 'supplier_id'),
    ]


@transaction.atomic
def create_writeoff(
    *,
    direction: str,
    amount,
    writeoff_date: date,
    target_type: str,
    target_id: str,
    target_number: str = '',
    client_id: Optional[str] = None,
    supplier_id: Optional[str] = None,
    receipt_id: Optional[str] = None,
    payment_id: Optional[str] = None,
    operator: str = '',
    remark: str = '',
    creator=None,
) -> WriteOff:
    obj = WriteOff(
        number=WriteOff.get_number(),
        direction=direction,
        client_id=client_id or None,
        supplier_id=supplier_id or None,
        writeoff_date=writeoff_date,
        amount=to_money(amount),
        receipt_id=receipt_id or None,
        payment_id=payment_id or None,
        target_type=target_type,
        target_id=str(target_id),
        target_number=target_number or '',
        status='confirmed',
        operator=operator or '',
        remark=remark or None,
    )
    if creator is not None:
        obj.sys_creator = creator
    obj.save()
    return obj


def _resolve_target(item, is_receipt: bool):
    if is_receipt:
        if getattr(item, 'sales_out_id', None):
            return 'sales_out', str(item.sales_out_id), getattr(item.sales_out, 'number', '') or ''
        if getattr(item, 'sales_order_id', None):
            return 'sales_order', str(item.sales_order_id), getattr(item.sales_order, 'number', '') or ''
    else:
        if getattr(item, 'purchase_in_id', None):
            return 'purchase_in', str(item.purchase_in_id), getattr(item.purchase_in, 'number', '') or ''
        if getattr(item, 'purchase_order_id', None):
            return (
                'purchase_order',
                str(item.purchase_order_id),
                getattr(item.purchase_order, 'number', '') or '',
            )
    return None, None, ''


def record_from_receipt(receipt, *, operator: str = '', request=None) -> list[WriteOff]:
    """收款完成：为每条明细落一条核销记录（无来源明细的记录为「期初往来」，跳过）。"""
    created = []
    for item in receipt.items.all():
        target_type, target_id, target_number = _resolve_target(item, is_receipt=True)
        if not target_id:
            continue
        created.append(
            create_writeoff(
                direction='receivable',
                amount=item.amount,
                writeoff_date=receipt.receipt_date,
                target_type=target_type,
                target_id=target_id,
                target_number=target_number,
                client_id=str(receipt.client_id) if receipt.client_id else None,
                receipt_id=str(receipt.id),
                operator=operator,
                remark=getattr(item, 'remark', None) or getattr(receipt, 'remark', None) or '',
                creator=getattr(receipt, 'sys_creator', None),
            )
        )
    if created:
        audit(
            biz_type='writeoff',
            action='writeoff',
            biz_id=str(receipt.id),
            biz_number=getattr(receipt, 'number', '') or '',
            snapshot_after={
                'count': len(created),
                'amount': str(sum((w.amount for w in created), Decimal('0'))),
            },
            request=request,
            operator=operator or _fallback_operator(receipt),
            remark='收款完成，自动核销',
        )
    return created


def record_from_payment(payment, *, operator: str = '', request=None) -> list[WriteOff]:
    """付款完成：为每条明细落一条核销记录。"""
    created = []
    for item in payment.items.all():
        target_type, target_id, target_number = _resolve_target(item, is_receipt=False)
        if not target_id:
            continue
        created.append(
            create_writeoff(
                direction='payable',
                amount=item.amount,
                writeoff_date=payment.payment_date,
                target_type=target_type,
                target_id=target_id,
                target_number=target_number,
                supplier_id=str(payment.supplier_id) if payment.supplier_id else None,
                payment_id=str(payment.id),
                operator=operator,
                remark=getattr(item, 'remark', None) or getattr(payment, 'remark', None) or '',
                creator=getattr(payment, 'sys_creator', None),
            )
        )
    if created:
        audit(
            biz_type='writeoff',
            action='writeoff',
            biz_id=str(payment.id),
            biz_number=getattr(payment, 'number', '') or '',
            snapshot_after={
                'count': len(created),
                'amount': str(sum((w.amount for w in created), Decimal('0'))),
            },
            request=request,
            operator=operator or _fallback_operator(payment),
            remark='付款完成，自动核销',
        )
    return created


@transaction.atomic
def reverse_by_receipt(receipt, *, request=None) -> int:
    n = WriteOff.objects.filter(receipt_id=receipt.id, status='confirmed').update(
        status='reversed', reversed_at=timezone.now()
    )
    if n:
        # FIN-P1-07：反核销是冲抵账务的动作，必须留痕
        audit(
            biz_type='writeoff',
            action='writeoff_reverse',
            biz_id=str(receipt.id),
            biz_number=getattr(receipt, 'number', '') or '',
            snapshot_after={'reversed_count': n},
            request=request,
            operator=_fallback_operator(receipt),
            remark='收款单撤销完成，整单反核销',
        )
    return n


@transaction.atomic
def reverse_by_payment(payment, *, request=None) -> int:
    n = WriteOff.objects.filter(payment_id=payment.id, status='confirmed').update(
        status='reversed', reversed_at=timezone.now()
    )
    if n:
        audit(
            biz_type='writeoff',
            action='writeoff_reverse',
            biz_id=str(payment.id),
            biz_number=getattr(payment, 'number', '') or '',
            snapshot_after={'reversed_count': n},
            request=request,
            operator=_fallback_operator(payment),
            remark='付款单撤销完成，整单反核销',
        )
    return n


def list_writeoffs(
    *,
    direction: Optional[str] = None,
    client_id: Optional[str] = None,
    supplier_id: Optional[str] = None,
    target_type: Optional[str] = None,
    target_id: Optional[str] = None,
    status: Optional[str] = None,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
):
    qs = WriteOff.objects.filter(is_deleted=False)
    if direction:
        qs = qs.filter(direction=direction)
    if client_id:
        qs = qs.filter(client_id=client_id)
    if supplier_id:
        qs = qs.filter(supplier_id=supplier_id)
    if target_type:
        qs = qs.filter(target_type=target_type)
    if target_id:
        qs = qs.filter(target_id=target_id)
    if status:
        qs = qs.filter(status=status)
    if start_date:
        qs = qs.filter(writeoff_date__gte=start_date)
    if end_date:
        qs = qs.filter(writeoff_date__lte=end_date)
    return qs.select_related('client', 'supplier', 'receipt', 'payment')


def unsettled_documents(
    *, direction: str, client_id: Optional[str] = None, supplier_id: Optional[str] = None, user=None
) -> list[dict]:
    """
    未结清单据（贸易一体）：出库/入库 + 期初未核。
    返回字段兼容自动核销 plan_allocation。
    """
    from core.erp.arap_service import list_open_items

    items = list_open_items(
        direction=direction,
        client_id=client_id,
        supplier_id=supplier_id,
        include_advance=False,
        user=user,
    )
    rows = []
    for r in items:
        if r['item_type'] not in ('sales_out', 'purchase_in', 'opening'):
            continue
        rows.append({
            'target_type': r['item_type'],
            'target_id': r['item_id'],
            'target_number': r['number'],
            'doc_date': r.get('biz_date'),
            'total_amount': r['original_amount'],
            'settled_amount': r['settled_amount'],
            'open_amount': r['open_amount'],
        })
    rows.sort(key=lambda row: (row['doc_date'] or date.min, row['target_number'] or ''))
    return rows


def plan_allocation(rows: list[dict], amount) -> tuple[list[dict], Decimal]:
    """
    自动核销分配方案：按单据日期由早到晚依次占用，返回 (明细, 未分配余额)。
    只算方案不改库，落库由 settle_service 统一执行。
    """
    remaining = to_money(amount)
    plan: list[dict] = []
    for row in rows:
        if remaining <= 0:
            break
        take = to_money(min(row['open_amount'], remaining))
        if take <= 0:
            continue
        item = dict(row)
        item['amount'] = take
        plan.append(item)
        remaining = to_money(remaining - take)
    return plan, remaining
