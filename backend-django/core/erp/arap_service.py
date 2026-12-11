# -*- coding: utf-8 -*-
"""
贸易一体往来：未结项、客商余额、预收预付池、冲抵。

口径：
- 应收主单 = 销售出库；应付主单 = 采购入库
- 期初 = client/supplier.initial_arrears_amount − 已核销 opening
- 预收/预付 = AdvanceBalance.amount
- 净应收 = 出库未收 + 期初未核 − 预收；净应付对称
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Optional

from django.db import transaction
from django.db.models import Sum

from common.business_exceptions import raise_business_error
from common.data_scope import apply_data_scope, object_in_scope, resolve_data_scope
from common.error_codes import ErrorCode
from core.erp.arap_model import AdvanceBalance
from core.erp.finance_audit_service import record as audit
from core.erp.money_utils import to_money
from core.erp.writeoff_model import WriteOff
from core.erp.writeoff_service import create_writeoff

_OPEN_STATUSES = ('approved', 'processing', 'completed')
# S83：已审退货计入往来贷项
_RETURN_STATUSES = ('approved', 'completed')


def _money(v) -> Decimal:
    return to_money(v or 0)


def purchase_in_return_credit(purchase_in_id: str) -> Decimal:
    """已审采购退货冲减该入库单的应付贷项（价税合计 − 已退款）。"""
    from core.erp.purchase_model import PurchaseReturn

    qs = PurchaseReturn.objects.filter(
        purchase_in_id=purchase_in_id,
        status__in=_RETURN_STATUSES,
        is_deleted=False,
    )
    total = _money(qs.aggregate(s=Sum('total_amount'))['s'])
    refunded = _money(qs.aggregate(s=Sum('refund_amount'))['s'])
    return max(total - refunded, Decimal('0'))


def sales_out_return_credit(sales_out_id: str) -> Decimal:
    """已审销售退货冲减该出库单的应收贷项。"""
    from core.erp.sales_model import SalesReturn

    qs = SalesReturn.objects.filter(
        sales_out_id=sales_out_id,
        status__in=_RETURN_STATUSES,
        is_deleted=False,
    )
    total = _money(qs.aggregate(s=Sum('total_amount'))['s'])
    refunded = _money(qs.aggregate(s=Sum('refund_amount'))['s'])
    return max(total - refunded, Decimal('0'))


def purchase_in_open_amount(doc) -> Decimal:
    """入库单净待付 = 总额 − 已付 − 已审退货贷项。"""
    return max(
        _money(doc.total_amount) - _money(doc.paid_amount) - purchase_in_return_credit(str(doc.id)),
        Decimal('0'),
    )


def sales_out_open_amount(doc) -> Decimal:
    """出库单净待收 = 总额 − 已收 − 已审退货贷项。"""
    return max(
        _money(doc.total_amount) - _money(doc.received_amount) - sales_out_return_credit(str(doc.id)),
        Decimal('0'),
    )


def orphan_purchase_return_credit(*, supplier_id: str) -> Decimal:
    """无来源入库关联的已审采购退货贷项余额。"""
    from core.erp.purchase_model import PurchaseReturn

    qs = PurchaseReturn.objects.filter(
        supplier_id=supplier_id,
        purchase_in_id__isnull=True,
        status__in=_RETURN_STATUSES,
        is_deleted=False,
    )
    total = _money(qs.aggregate(s=Sum('total_amount'))['s'])
    refunded = _money(qs.aggregate(s=Sum('refund_amount'))['s'])
    return max(total - refunded, Decimal('0'))


def orphan_sales_return_credit(*, client_id: str) -> Decimal:
    from core.erp.sales_model import SalesReturn

    qs = SalesReturn.objects.filter(
        client_id=client_id,
        sales_out_id__isnull=True,
        status__in=_RETURN_STATUSES,
        is_deleted=False,
    )
    total = _money(qs.aggregate(s=Sum('total_amount'))['s'])
    refunded = _money(qs.aggregate(s=Sum('refund_amount'))['s'])
    return max(total - refunded, Decimal('0'))


def _advance_in_scope(advance, user) -> bool:
    """预收/预付可见性：以资金来源单为准，订单归属不单独收紧。

    历史「全部关联均需在范围」过严：用户看得到收款单却看不到对应预收。
    优先 source_receipt / source_payment；无资金来源时再看订单或创建人。
    """
    from common.data_scope import ResourceScopeSpec

    if advance.source_receipt_id:
        return object_in_scope(advance.source_receipt, user, 'receipt')
    if advance.source_payment_id:
        return object_in_scope(advance.source_payment, user, 'payment')
    if advance.sales_order_id:
        return object_in_scope(advance.sales_order, user, 'sales_order')
    if advance.purchase_order_id:
        return object_in_scope(advance.purchase_order, user, 'purchase_order')
    return object_in_scope(
        advance, user, spec=ResourceScopeSpec(creator_field='sys_creator_id')
    )


def _visible_arap_scope(*, direction: str, user):
    """Return visible trade IDs, partner IDs and advance IDs for AR/AP reads."""
    if not user:
        return None
    ctx = resolve_data_scope(user)
    if ctx.is_all:
        return None
    from core.erp.base_model import Client, Supplier
    from core.erp.finance_model import Payment, Receipt
    from core.erp.purchase_model import PurchaseIn
    from core.erp.sales_model import SalesOut

    if direction == 'receivable':
        docs = apply_data_scope(SalesOut.objects.filter(is_deleted=False), user, 'sales_out')
        cash = apply_data_scope(Receipt.objects.filter(is_deleted=False), user, 'receipt')
        partner_model = Client
        doc_ids = {str(v) for v in docs.values_list('id', flat=True)}
        partner_ids = {str(v) for v in docs.values_list('client_id', flat=True) if v}
        partner_ids |= {str(v) for v in cash.values_list('client_id', flat=True) if v}
    else:
        docs = apply_data_scope(PurchaseIn.objects.filter(is_deleted=False), user, 'purchase_in')
        cash = apply_data_scope(Payment.objects.filter(is_deleted=False), user, 'payment')
        partner_model = Supplier
        doc_ids = {str(v) for v in docs.values_list('id', flat=True)}
        partner_ids = {str(v) for v in docs.values_list('supplier_id', flat=True) if v}
        partner_ids |= {str(v) for v in cash.values_list('supplier_id', flat=True) if v}
    partner_ids |= {
        str(v) for v in partner_model.objects.filter(
            is_deleted=False, sys_creator_id=user.id
        ).values_list('id', flat=True)
    }

    advance_ids = set()
    adv_dir = 'advance_receipt' if direction == 'receivable' else 'advance_payment'
    advances = AdvanceBalance.objects.filter(is_deleted=False, direction=adv_dir).select_related(
        'source_receipt', 'source_payment', 'sales_order', 'purchase_order'
    )
    for advance in advances:
        if _advance_in_scope(advance, user):
            advance_ids.add(str(advance.id))
            partner_id = advance.client_id if direction == 'receivable' else advance.supplier_id
            if partner_id:
                partner_ids.add(str(partner_id))

    return {'doc_ids': doc_ids, 'partner_ids': partner_ids, 'advance_ids': advance_ids}


def opening_settled_amount(*, direction: str, partner_id: str) -> Decimal:
    qs = WriteOff.objects.filter(
        is_deleted=False,
        status='confirmed',
        target_type='opening',
        target_id=str(partner_id),
        direction='receivable' if direction == 'receivable' else 'payable',
    )
    return _money(qs.aggregate(s=Sum('amount'))['s'])


def opening_open_amount(*, direction: str, partner_id: str, initial) -> Decimal:
    return max(_money(initial) - opening_settled_amount(direction=direction, partner_id=partner_id), Decimal('0'))


def advance_pool_total(*, direction: str, client_id: Optional[str] = None, supplier_id: Optional[str] = None, user=None) -> Decimal:
    adv_dir = 'advance_receipt' if direction == 'receivable' else 'advance_payment'
    qs = AdvanceBalance.objects.filter(is_deleted=False, direction=adv_dir, amount__gt=0)
    if client_id:
        qs = qs.filter(client_id=client_id)
    if supplier_id:
        qs = qs.filter(supplier_id=supplier_id)
    scope = _visible_arap_scope(direction=direction, user=user)
    if scope is not None:
        qs = qs.filter(id__in=scope['advance_ids'])
    return _money(qs.aggregate(s=Sum('amount'))['s'])


def list_advances(
    *,
    direction: str,
    client_id: Optional[str] = None,
    supplier_id: Optional[str] = None,
    only_open: bool = True,
    user=None,
) -> list[dict]:
    adv_dir = 'advance_receipt' if direction == 'receivable' else 'advance_payment'
    qs = AdvanceBalance.objects.filter(is_deleted=False, direction=adv_dir)
    if client_id:
        qs = qs.filter(client_id=client_id)
    if supplier_id:
        qs = qs.filter(supplier_id=supplier_id)
    scope = _visible_arap_scope(direction=direction, user=user)
    if scope is not None:
        qs = qs.filter(id__in=scope['advance_ids'])
    if only_open:
        qs = qs.filter(amount__gt=0)
    qs = qs.select_related('client', 'supplier', 'source_receipt', 'source_payment').order_by(
        'advance_date', 'sys_create_datetime'
    )
    rows = []
    for a in qs:
        rows.append({
            'id': str(a.id),
            'item_type': adv_dir,
            'direction': direction,
            'partner_id': str(a.client_id or a.supplier_id or ''),
            'number': getattr(a.source_receipt, 'number', None)
            or getattr(a.source_payment, 'number', None)
            or str(a.id)[:8],
            'biz_date': a.advance_date,
            'original_amount': _money(a.original_amount),
            'settled_amount': _money(a.original_amount) - _money(a.amount),
            'open_amount': _money(a.amount),
            'age_days': max((date.today() - a.advance_date).days, 0) if a.advance_date else 0,
            'source_receipt_id': str(a.source_receipt_id) if a.source_receipt_id else None,
            'source_payment_id': str(a.source_payment_id) if a.source_payment_id else None,
            'remark': a.remark or '',
        })
    return rows


def list_open_items(
    *,
    direction: str,
    client_id: Optional[str] = None,
    supplier_id: Optional[str] = None,
    as_of: Optional[date] = None,
    include_advance: bool = True,
    user=None,
) -> list[dict]:
    """未结明细：出库/入库 + 期初 +（可选）预收预付。"""
    as_of = as_of or date.today()
    rows: list[dict] = []
    scope = _visible_arap_scope(direction=direction, user=user)

    if direction == 'receivable':
        from core.erp.base_model import Client
        from core.erp.sales_model import SalesOut

        clients = Client.objects.all()
        if client_id:
            clients = clients.filter(id=client_id)
        if scope is not None:
            clients = clients.filter(id__in=scope['partner_ids'])
        for client in clients.only('id', 'number', 'name', 'initial_arrears_amount'):
            open_amt = opening_open_amount(
                direction='receivable',
                partner_id=str(client.id),
                initial=client.initial_arrears_amount,
            )
            if open_amt > 0:
                rows.append({
                    'item_type': 'opening',
                    'item_id': str(client.id),
                    'partner_id': str(client.id),
                    'partner_number': client.number,
                    'partner_name': client.name,
                    'number': '期初往来',
                    'biz_date': None,
                    'original_amount': _money(client.initial_arrears_amount),
                    'settled_amount': opening_settled_amount(
                        direction='receivable', partner_id=str(client.id)
                    ),
                    'open_amount': open_amt,
                    'age_days': None,
                })

        docs = SalesOut.objects.filter(status__in=_OPEN_STATUSES, is_deleted=False)
        if scope is not None:
            docs = docs.filter(id__in=scope['doc_ids'])
        if client_id:
            docs = docs.filter(client_id=client_id)
        for doc in docs.select_related('client'):
            total = _money(doc.total_amount)
            settled = _money(doc.received_amount)
            credit = sales_out_return_credit(str(doc.id))
            open_amt = max(total - settled - credit, Decimal('0'))
            if open_amt <= 0:
                continue
            biz_date = doc.out_date
            rows.append({
                'item_type': 'sales_out',
                'item_id': str(doc.id),
                'partner_id': str(doc.client_id),
                'partner_number': getattr(doc.client, 'number', None),
                'partner_name': getattr(doc.client, 'name', None),
                'number': doc.number,
                'biz_date': biz_date,
                'original_amount': total,
                'settled_amount': settled + credit,
                'open_amount': open_amt,
                'return_credit_amount': credit,
                'age_days': max((as_of - biz_date).days, 0) if biz_date else 0,
            })
        # 无来源销售退货贷项
        from core.erp.sales_model import SalesReturn

        ret_qs = SalesReturn.objects.filter(
            status__in=_RETURN_STATUSES, is_deleted=False, sales_out_id__isnull=True,
        ).select_related('client')
        if client_id:
            ret_qs = ret_qs.filter(client_id=client_id)
        if scope is not None:
            ret_qs = ret_qs.filter(client_id__in=scope['partner_ids'])
        for ret in ret_qs:
            open_amt = max(_money(ret.total_amount) - _money(ret.refund_amount), Decimal('0'))
            if open_amt <= 0:
                continue
            rows.append({
                'item_type': 'sales_return',
                'item_id': str(ret.id),
                'partner_id': str(ret.client_id),
                'partner_number': getattr(ret.client, 'number', None),
                'partner_name': getattr(ret.client, 'name', None),
                'number': ret.number,
                'biz_date': ret.return_date,
                'original_amount': _money(ret.total_amount),
                'settled_amount': _money(ret.refund_amount),
                'open_amount': -open_amt,
                'is_credit': True,
                'age_days': max((as_of - ret.return_date).days, 0) if ret.return_date else 0,
            })
    else:
        from core.erp.base_model import Supplier
        from core.erp.purchase_model import PurchaseIn

        suppliers = Supplier.objects.all()
        if supplier_id:
            suppliers = suppliers.filter(id=supplier_id)
        if scope is not None:
            suppliers = suppliers.filter(id__in=scope['partner_ids'])
        for supplier in suppliers.only('id', 'number', 'name', 'initial_arrears_amount'):
            open_amt = opening_open_amount(
                direction='payable',
                partner_id=str(supplier.id),
                initial=supplier.initial_arrears_amount,
            )
            if open_amt > 0:
                rows.append({
                    'item_type': 'opening',
                    'item_id': str(supplier.id),
                    'partner_id': str(supplier.id),
                    'partner_number': supplier.number,
                    'partner_name': supplier.name,
                    'number': '期初往来',
                    'biz_date': None,
                    'original_amount': _money(supplier.initial_arrears_amount),
                    'settled_amount': opening_settled_amount(
                        direction='payable', partner_id=str(supplier.id)
                    ),
                    'open_amount': open_amt,
                    'age_days': None,
                })

        docs = PurchaseIn.objects.filter(status__in=_OPEN_STATUSES, is_deleted=False)
        if scope is not None:
            docs = docs.filter(id__in=scope['doc_ids'])
        if supplier_id:
            docs = docs.filter(supplier_id=supplier_id)
        for doc in docs.select_related('supplier'):
            total = _money(doc.total_amount)
            settled = _money(doc.paid_amount)
            credit = purchase_in_return_credit(str(doc.id))
            open_amt = max(total - settled - credit, Decimal('0'))
            if open_amt <= 0:
                continue
            biz_date = doc.in_date
            rows.append({
                'item_type': 'purchase_in',
                'item_id': str(doc.id),
                'partner_id': str(doc.supplier_id),
                'partner_number': getattr(doc.supplier, 'number', None),
                'partner_name': getattr(doc.supplier, 'name', None),
                'number': doc.number,
                'biz_date': biz_date,
                'original_amount': total,
                'settled_amount': settled + credit,
                'open_amount': open_amt,
                'return_credit_amount': credit,
                'age_days': max((as_of - biz_date).days, 0) if biz_date else 0,
            })
        from core.erp.purchase_model import PurchaseReturn

        ret_qs = PurchaseReturn.objects.filter(
            status__in=_RETURN_STATUSES, is_deleted=False, purchase_in_id__isnull=True,
        ).select_related('supplier')
        if supplier_id:
            ret_qs = ret_qs.filter(supplier_id=supplier_id)
        if scope is not None:
            ret_qs = ret_qs.filter(supplier_id__in=scope['partner_ids'])
        for ret in ret_qs:
            open_amt = max(_money(ret.total_amount) - _money(ret.refund_amount), Decimal('0'))
            if open_amt <= 0:
                continue
            rows.append({
                'item_type': 'purchase_return',
                'item_id': str(ret.id),
                'partner_id': str(ret.supplier_id),
                'partner_number': getattr(ret.supplier, 'number', None),
                'partner_name': getattr(ret.supplier, 'name', None),
                'number': ret.number,
                'biz_date': ret.return_date,
                'original_amount': _money(ret.total_amount),
                'settled_amount': _money(ret.refund_amount),
                'open_amount': -open_amt,
                'is_credit': True,
                'age_days': max((as_of - ret.return_date).days, 0) if ret.return_date else 0,
            })

    if include_advance:
        for adv in list_advances(
            direction=direction, client_id=client_id, supplier_id=supplier_id,
            only_open=True, user=user,
        ):
            rows.append({
                'item_type': adv['item_type'],
                'item_id': adv['id'],
                'partner_id': adv['partner_id'],
                'partner_number': None,
                'partner_name': None,
                'number': f"预收 {adv['number']}" if direction == 'receivable' else f"预付 {adv['number']}",
                'biz_date': adv['biz_date'],
                'original_amount': adv['original_amount'],
                'settled_amount': adv['settled_amount'],
                'open_amount': adv['open_amount'],
                'age_days': adv['age_days'],
                'is_advance': True,
            })

    rows.sort(key=lambda r: (r.get('biz_date') or date.min, r.get('number') or ''))
    return rows


def partner_summaries(*, direction: str, partner_id: Optional[str] = None, user=None) -> list[dict]:
    """客商往来余额汇总（贸易一体口径）。"""
    as_of = date.today()
    results = []
    scope = _visible_arap_scope(direction=direction, user=user)

    if direction == 'receivable':
        from core.erp.base_model import Client
        from core.erp.sales_model import SalesOut

        clients = Client.objects.all()
        if partner_id:
            clients = clients.filter(id=partner_id)
        if scope is not None:
            clients = clients.filter(id__in=scope['partner_ids'])
        for client in clients:
            docs = SalesOut.objects.filter(
                client_id=client.id, status__in=_OPEN_STATUSES, is_deleted=False
            )
            if scope is not None:
                docs = docs.filter(id__in=scope['doc_ids'])
            business = Decimal('0')
            settled_doc = Decimal('0')
            open_doc = Decimal('0')
            overdue = 0
            return_credit = Decimal('0')
            for doc in docs.only('id', 'total_amount', 'received_amount', 'out_date'):
                total = _money(doc.total_amount)
                settled = _money(doc.received_amount)
                credit = sales_out_return_credit(str(doc.id))
                open_amt = max(total - settled - credit, Decimal('0'))
                business += total
                settled_doc += settled
                return_credit += credit
                open_doc += open_amt
                if open_amt > 0 and doc.out_date and (as_of - doc.out_date).days > 30:
                    overdue += 1
            orphan_credit = orphan_sales_return_credit(client_id=str(client.id))
            opening_open = opening_open_amount(
                direction='receivable',
                partner_id=str(client.id),
                initial=client.initial_arrears_amount,
            )
            advance = advance_pool_total(direction='receivable', client_id=str(client.id), user=user)
            net = open_doc + opening_open - advance - orphan_credit
            results.append({
                'partner_id': str(client.id),
                'partner_number': client.number,
                'partner_name': client.name,
                'initial_arrears_amount': _money(client.initial_arrears_amount),
                'opening_open_amount': opening_open,
                'total_business_amount': business,
                'total_paid_amount': settled_doc,
                'document_open_amount': open_doc,
                'return_credit_amount': return_credit + orphan_credit,
                'advance_amount': advance,
                'arrears_amount': net,
                'has_arrears': net > 0,
                'overdue_count': overdue,
            })
    else:
        from core.erp.base_model import Supplier
        from core.erp.purchase_model import PurchaseIn

        suppliers = Supplier.objects.all()
        if partner_id:
            suppliers = suppliers.filter(id=partner_id)
        if scope is not None:
            suppliers = suppliers.filter(id__in=scope['partner_ids'])
        for supplier in suppliers:
            docs = PurchaseIn.objects.filter(
                supplier_id=supplier.id, status__in=_OPEN_STATUSES, is_deleted=False
            )
            if scope is not None:
                docs = docs.filter(id__in=scope['doc_ids'])
            business = Decimal('0')
            settled_doc = Decimal('0')
            open_doc = Decimal('0')
            overdue = 0
            return_credit = Decimal('0')
            for doc in docs.only('id', 'total_amount', 'paid_amount', 'in_date'):
                total = _money(doc.total_amount)
                settled = _money(doc.paid_amount)
                credit = purchase_in_return_credit(str(doc.id))
                open_amt = max(total - settled - credit, Decimal('0'))
                business += total
                settled_doc += settled
                return_credit += credit
                open_doc += open_amt
                if open_amt > 0 and doc.in_date and (as_of - doc.in_date).days > 30:
                    overdue += 1
            orphan_credit = orphan_purchase_return_credit(supplier_id=str(supplier.id))
            opening_open = opening_open_amount(
                direction='payable',
                partner_id=str(supplier.id),
                initial=supplier.initial_arrears_amount,
            )
            advance = advance_pool_total(direction='payable', supplier_id=str(supplier.id), user=user)
            net = open_doc + opening_open - advance - orphan_credit
            results.append({
                'partner_id': str(supplier.id),
                'partner_number': supplier.number,
                'partner_name': supplier.name,
                'initial_arrears_amount': _money(supplier.initial_arrears_amount),
                'opening_open_amount': opening_open,
                'total_business_amount': business,
                'total_paid_amount': settled_doc,
                'document_open_amount': open_doc,
                'return_credit_amount': return_credit + orphan_credit,
                'advance_amount': advance,
                'arrears_amount': net,
                'has_arrears': net > 0,
                'overdue_count': overdue,
            })

    results.sort(key=lambda r: Decimal(str(r['arrears_amount'])), reverse=True)
    return results


def resolve_receipt_settle_type(item) -> str:
    """推断收款明细结算类型（兼容旧数据）。"""
    explicit = (getattr(item, 'settle_type', None) or '').strip()
    if explicit in ('sales_out', 'opening', 'advance'):
        return explicit
    if getattr(item, 'sales_out_id', None):
        return 'sales_out'
    # 旧「无来源」按预收；期初需显式 settle_type=opening
    return 'advance'


def resolve_payment_settle_type(item) -> str:
    explicit = (getattr(item, 'settle_type', None) or '').strip()
    if explicit in ('purchase_in', 'opening', 'advance'):
        return explicit
    if getattr(item, 'purchase_in_id', None):
        return 'purchase_in'
    return 'advance'


def split_receipt_amounts(receipt) -> dict:
    ar = Decimal('0')
    advance = Decimal('0')
    opening = Decimal('0')
    for item in receipt.items.all():
        amt = _money(item.amount)
        kind = resolve_receipt_settle_type(item)
        if kind == 'sales_out':
            ar += amt
        elif kind == 'opening':
            opening += amt
        else:
            advance += amt
    return {'ar': ar, 'opening': opening, 'advance': advance, 'total': ar + opening + advance}


def split_payment_amounts(payment) -> dict:
    ap = Decimal('0')
    advance = Decimal('0')
    opening = Decimal('0')
    for item in payment.items.all():
        amt = _money(item.amount)
        kind = resolve_payment_settle_type(item)
        if kind == 'purchase_in':
            ap += amt
        elif kind == 'opening':
            opening += amt
        else:
            advance += amt
    return {'ap': ap, 'opening': opening, 'advance': advance, 'total': ap + opening + advance}


@transaction.atomic
def sync_advances_from_receipt(receipt, *, reverse: bool = False, request=None):
    """完成收款时入预收池；撤销时冲回。"""
    if reverse:
        for adv in AdvanceBalance.objects.select_for_update().filter(
            source_receipt_id=receipt.id, is_deleted=False
        ):
            # 若已部分冲抵，禁止简单冲回
            if _money(adv.amount) < _money(adv.original_amount):
                raise_business_error(
                    ErrorCode.COMMON_VALIDATION_ERROR,
                    f'预收 {adv.id} 已部分冲抵，请先反冲抵后再撤销收款单',
                )
            adv.is_deleted = True
            adv.amount = Decimal('0')
            adv.save(update_fields=['is_deleted', 'amount', 'sys_update_datetime'])
        return

    for item in receipt.items.all():
        if resolve_receipt_settle_type(item) != 'advance':
            continue
        amt = _money(item.amount)
        if amt <= 0:
            continue
        AdvanceBalance.objects.create(
            direction='advance_receipt',
            client_id=receipt.client_id,
            source_receipt_id=receipt.id,
            sales_order_id=item.sales_order_id,
            original_amount=amt,
            amount=amt,
            advance_date=receipt.receipt_date,
            remark=getattr(item, 'remark', None) or getattr(receipt, 'remark', None),
            sys_creator=getattr(receipt, 'sys_creator', None),
        )


@transaction.atomic
def sync_advances_from_payment(payment, *, reverse: bool = False, request=None):
    if reverse:
        for adv in AdvanceBalance.objects.select_for_update().filter(
            source_payment_id=payment.id, is_deleted=False
        ):
            if _money(adv.amount) < _money(adv.original_amount):
                raise_business_error(
                    ErrorCode.COMMON_VALIDATION_ERROR,
                    f'预付 {adv.id} 已部分冲抵，请先反冲抵后再撤销付款单',
                )
            adv.is_deleted = True
            adv.amount = Decimal('0')
            adv.save(update_fields=['is_deleted', 'amount', 'sys_update_datetime'])
        return

    for item in payment.items.all():
        if resolve_payment_settle_type(item) != 'advance':
            continue
        amt = _money(item.amount)
        if amt <= 0:
            continue
        AdvanceBalance.objects.create(
            direction='advance_payment',
            supplier_id=payment.supplier_id,
            source_payment_id=payment.id,
            purchase_order_id=item.purchase_order_id,
            original_amount=amt,
            amount=amt,
            advance_date=payment.payment_date,
            remark=getattr(item, 'remark', None) or getattr(payment, 'remark', None),
            sys_creator=getattr(payment, 'sys_creator', None),
        )


@transaction.atomic
def apply_advance(
    *,
    direction: str,
    apply_date: date,
    applications: list[dict],
    client_id: Optional[str] = None,
    supplier_id: Optional[str] = None,
    advance_id: Optional[str] = None,
    operator: str = '',
    creator=None,
    request=None,
) -> dict:
    """
    预收冲应收 / 预付冲应付。
    applications: [{target_type, target_id, amount}]  target_type=sales_out|purchase_in|opening
    """
    from core.erp.ledger_service import sync_advance_apply_voucher
    from core.erp.arap_model import AdvanceApplication, AdvanceApplicationLine
    from core.erp.purchase_model import PurchaseIn
    from core.erp.sales_model import SalesOut
    from core.erp.settle_service import (
        _adjust_settled_amount,
        _recompute_purchase_order_paid_amounts,
        _recompute_sales_order_received_amounts,
    )

    if direction not in ('receivable', 'payable'):
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, 'direction 无效')
    if not applications:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '请选择冲抵明细')

    adv_dir = 'advance_receipt' if direction == 'receivable' else 'advance_payment'
    total_need = sum((_money(a.get('amount')) for a in applications), Decimal('0'))
    if total_need <= 0:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '冲抵金额必须大于 0')

    adv_qs = AdvanceBalance.objects.select_for_update().filter(
        is_deleted=False, direction=adv_dir, amount__gt=0
    )
    if advance_id:
        adv_qs = adv_qs.filter(id=advance_id)
    if client_id:
        adv_qs = adv_qs.filter(client_id=client_id)
    if supplier_id:
        adv_qs = adv_qs.filter(supplier_id=supplier_id)
    advances = list(
        adv_qs.select_related(
            'source_receipt', 'source_payment', 'sales_order', 'purchase_order'
        ).order_by('advance_date', 'sys_create_datetime')
    )
    if request is not None and getattr(request, 'auth', None):
        advances = [a for a in advances if _advance_in_scope(a, request.auth)]
    pool = sum((_money(a.amount) for a in advances), Decimal('0'))
    if pool < total_need:
        raise_business_error(
            ErrorCode.COMMON_VALIDATION_ERROR,
            f'预收/预付余额不足（可用 {pool}，需要 {total_need}）',
        )

    application = AdvanceApplication.objects.create(
        direction=direction,
        application_date=apply_date,
        amount=total_need,
        remark='预收冲应收' if direction == 'receivable' else '预付冲应付',
        sys_creator=creator,
    )

    created_writeoffs = []
    affected_sales_orders = set()
    affected_purchase_orders = set()
    for app in applications:
        amount = _money(app.get('amount'))
        target_type = app.get('target_type')
        target_id = str(app.get('target_id') or '')
        if amount <= 0 or not target_type or not target_id:
            raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '冲抵明细不完整')

        target_number = ''
        if target_type == 'sales_out':
            doc = SalesOut.objects.select_for_update().filter(id=target_id).first()
            if not doc:
                raise_business_error(ErrorCode.ERP_DOCUMENT_NOT_FOUND, '销售出库单不存在', status_code=404)
            _adjust_settled_amount(SalesOut, target_id, 'received_amount', amount, '销售出库单')
            if doc.sales_order_id:
                affected_sales_orders.add(str(doc.sales_order_id))
            target_number = doc.number
            client_id = client_id or str(doc.client_id)
        elif target_type == 'purchase_in':
            doc = PurchaseIn.objects.select_for_update().filter(id=target_id).first()
            if not doc:
                raise_business_error(ErrorCode.ERP_DOCUMENT_NOT_FOUND, '采购入库单不存在', status_code=404)
            _adjust_settled_amount(PurchaseIn, target_id, 'paid_amount', amount, '采购入库单')
            if doc.purchase_order_id:
                affected_purchase_orders.add(str(doc.purchase_order_id))
            target_number = doc.number
            supplier_id = supplier_id or str(doc.supplier_id)
        elif target_type == 'opening':
            open_amt = opening_open_amount(
                direction=direction,
                partner_id=target_id,
                initial=_partner_initial(direction, target_id),
            )
            if amount > open_amt:
                raise_business_error(
                    ErrorCode.ERP_WRITEOFF_EXCEEDED,
                    f'期初往来冲抵超出未核销余额 {open_amt}',
                )
            target_number = '期初往来'
            if direction == 'receivable':
                client_id = client_id or target_id
            else:
                supplier_id = supplier_id or target_id
        else:
            raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, f'不支持的冲抵目标 {target_type}')

        created_writeoffs.append(
            create_writeoff(
                direction=direction,
                amount=amount,
                writeoff_date=apply_date,
                target_type=target_type,
                target_id=target_id,
                target_number=target_number,
                client_id=client_id if direction == 'receivable' else None,
                supplier_id=supplier_id if direction == 'payable' else None,
                operator=operator,
                remark='预收冲应收' if direction == 'receivable' else '预付冲应付',
                creator=creator,
            )
        )

    # 扣减预收/预付池 FIFO
    remaining = total_need
    used_advances = []
    source_allocations = []
    for adv in advances:
        if remaining <= 0:
            break
        take = min(_money(adv.amount), remaining)
        adv.amount = _money(adv.amount) - take
        adv.save(update_fields=['amount', 'sys_update_datetime'])
        used_advances.append({'id': str(adv.id), 'amount': take})
        source_allocations.append([adv, take])
        if direction == 'receivable' and adv.sales_order_id:
            affected_sales_orders.add(str(adv.sales_order_id))
        if direction == 'payable' and adv.purchase_order_id:
            affected_purchase_orders.add(str(adv.purchase_order_id))
        remaining -= take

    source_index = 0
    source_left = source_allocations[0][1] if source_allocations else Decimal('0')
    for writeoff in created_writeoffs:
        target_left = _money(writeoff.amount)
        while target_left > 0:
            source, _ = source_allocations[source_index]
            applied = min(target_left, source_left)
            AdvanceApplicationLine.objects.create(
                application=application,
                advance_balance=source,
                writeoff=writeoff,
                amount=applied,
                sys_creator=creator,
            )
            target_left -= applied
            source_left -= applied
            if source_left <= 0 and source_index + 1 < len(source_allocations):
                source_index += 1
                source_left = source_allocations[source_index][1]

    _recompute_sales_order_received_amounts(affected_sales_orders)
    _recompute_purchase_order_paid_amounts(affected_purchase_orders)

    voucher = sync_advance_apply_voucher(
        direction=direction,
        amount=total_need,
        apply_date=apply_date,
        client_id=client_id,
        supplier_id=supplier_id,
        writeoff_ids=[str(w.id) for w in created_writeoffs],
        application_id=str(application.id),
    )
    application.voucher_id = str(voucher.id) if voucher else None
    application.save(update_fields=['voucher_id', 'sys_update_datetime'])

    audit(
        biz_type='writeoff',
        action='writeoff',
        biz_id=str(client_id or supplier_id or ''),
        biz_number=f'预收冲抵-{apply_date}',
        snapshot_after={
            'amount': str(total_need),
            'count': len(created_writeoffs),
            'advances': used_advances,
            'voucher': getattr(voucher, 'number', None),
        },
        request=request,
        operator=operator,
        remark='预收冲应收' if direction == 'receivable' else '预付冲应付',
    )
    return {
        'amount': total_need,
        'writeoff_count': len(created_writeoffs),
        'writeoff_ids': [str(w.id) for w in created_writeoffs],
        'voucher_number': getattr(voucher, 'number', None),
        'advances_used': used_advances,
        'application_id': str(application.id),
    }


@transaction.atomic
def reverse_advance_application(application_id: str, *, operator='', request=None):
    from django.utils import timezone
    from core.erp.arap_model import AdvanceApplication, AdvanceApplicationLine
    from core.erp.ledger_service import find_active_auto_voucher, void_voucher
    from core.erp.purchase_model import PurchaseIn
    from core.erp.sales_model import SalesOut
    from core.erp.settle_service import (
        _adjust_settled_amount,
        _recompute_purchase_order_paid_amounts,
        _recompute_sales_order_received_amounts,
    )

    application = AdvanceApplication.objects.select_for_update().get(id=application_id, is_deleted=False)
    if application.status == 'reversed':
        return {'id': str(application.id), 'status': application.status, 'voucher_id': application.voucher_id}
    affected_sales_orders, affected_purchase_orders = set(), set()
    lines = list(application.lines.select_for_update().select_related('advance_balance', 'writeoff'))
    if not lines or any(line.writeoff.status != 'confirmed' for line in lines):
        raise_business_error(
            ErrorCode.COMMON_VALIDATION_ERROR,
            '冲抵明细缺失或已被其他操作反核销，不能自动撤销',
        )
    writeoff_amounts = {}
    for line in lines:
        advance = line.advance_balance
        advance.amount = Decimal(str(advance.amount or 0)) + Decimal(str(line.amount))
        advance.save(update_fields=['amount', 'sys_update_datetime'])
        writeoff = line.writeoff
        writeoff_amounts[writeoff.id] = (writeoff, writeoff_amounts.get(writeoff.id, (None, Decimal('0')))[1] + Decimal(str(line.amount)))
        if advance.sales_order_id:
            affected_sales_orders.add(str(advance.sales_order_id))
        if advance.purchase_order_id:
            affected_purchase_orders.add(str(advance.purchase_order_id))

    for writeoff, amount in writeoff_amounts.values():
        if writeoff.status != 'confirmed':
            continue
        if writeoff.target_type == 'sales_out':
            doc = SalesOut.objects.select_for_update().get(id=writeoff.target_id)
            _adjust_settled_amount(SalesOut, writeoff.target_id, 'received_amount', -amount, '销售出库单')
            if doc.sales_order_id:
                affected_sales_orders.add(str(doc.sales_order_id))
        elif writeoff.target_type == 'purchase_in':
            doc = PurchaseIn.objects.select_for_update().get(id=writeoff.target_id)
            _adjust_settled_amount(PurchaseIn, writeoff.target_id, 'paid_amount', -amount, '采购入库单')
            if doc.purchase_order_id:
                affected_purchase_orders.add(str(doc.purchase_order_id))
        writeoff.status = 'reversed'
        writeoff.reversed_at = timezone.now()
        writeoff.save(update_fields=['status', 'reversed_at', 'sys_update_datetime'])

    voucher = find_active_auto_voucher('advance_apply', str(application.id))
    if voucher:
        void_voucher(voucher, remark=f'预收预付冲抵撤销 {application.id}', request=request)
    application.status = 'reversed'
    application.sys_modifier_id = getattr(request, 'auth', None).id if getattr(request, 'auth', None) else None
    application.save(update_fields=['status', 'sys_modifier', 'sys_update_datetime'])
    _recompute_sales_order_received_amounts(affected_sales_orders)
    _recompute_purchase_order_paid_amounts(affected_purchase_orders)
    audit(
        biz_type='writeoff', action='writeoff_reverse', biz_id=str(application.id),
        biz_number=f'冲抵撤销-{application.application_date}',
        snapshot_after={'amount': str(application.amount), 'line_count': len(lines)},
        request=request, operator=operator, remark='预收预付冲抵撤销',
    )
    return {'id': str(application.id), 'status': application.status, 'voucher_id': application.voucher_id}


def _partner_initial(direction: str, partner_id: str):
    if direction == 'receivable':
        from core.erp.base_model import Client

        obj = Client.objects.filter(id=partner_id).only('initial_arrears_amount').first()
    else:
        from core.erp.base_model import Supplier

        obj = Supplier.objects.filter(id=partner_id).only('initial_arrears_amount').first()
    return getattr(obj, 'initial_arrears_amount', 0) if obj else 0


def aging_partner_rows(
    *,
    direction: str,
    as_of: Optional[date] = None,
    partner_id: Optional[str] = None,
    only_with_balance: bool = True,
    user=None,
) -> list[dict]:
    """账龄（出库/入库未结 + 期初未核；预收预付单独列 advance_amount）。"""
    from core.erp.bad_debt_service import aging_bucket_key

    as_of = as_of or date.today()
    items = list_open_items(
        direction=direction,
        client_id=partner_id if direction == 'receivable' else None,
        supplier_id=partner_id if direction == 'payable' else None,
        as_of=as_of,
        include_advance=True,
        user=user,
    )
    rows_map: dict[str, dict] = {}

    def ensure(pid, number=None, name=None):
        if pid not in rows_map:
            rows_map[pid] = {
                'partner_id': pid,
                'partner_number': number,
                'partner_name': name,
                'opening_amount': Decimal('0'),
                'within_30': Decimal('0'),
                'within_60': Decimal('0'),
                'within_90': Decimal('0'),
                'over_90': Decimal('0'),
                'advance_amount': Decimal('0'),
                'total_amount': Decimal('0'),
                'net_amount': Decimal('0'),
            }
        return rows_map[pid]

    for item in items:
        pid = str(item.get('partner_id') or '')
        if not pid and item.get('item_type', '').startswith('advance'):
            continue
        if not pid:
            continue
        row = ensure(pid, item.get('partner_number'), item.get('partner_name'))
        open_amt = _money(item['open_amount'])
        itype = item['item_type']
        if itype in ('advance_receipt', 'advance_payment'):
            row['advance_amount'] += open_amt
            continue
        if itype == 'opening':
            row['opening_amount'] += open_amt
            row['total_amount'] += open_amt
            continue
        age = item.get('age_days')
        if age is None:
            age = 0
        key = aging_bucket_key(int(age))
        row[key] += open_amt
        row['total_amount'] += open_amt

    # 补全客商名称（预收行可能缺）
    if direction == 'receivable':
        from core.erp.base_model import Client

        for pid, row in rows_map.items():
            if not row.get('partner_name'):
                c = Client.objects.filter(id=pid).only('number', 'name').first()
                if c:
                    row['partner_number'] = c.number
                    row['partner_name'] = c.name
            adv = advance_pool_total(direction='receivable', client_id=pid, user=user)
            if adv and row['advance_amount'] == 0:
                row['advance_amount'] = adv
            row['net_amount'] = _money(row['total_amount']) - _money(row['advance_amount'])
    else:
        from core.erp.base_model import Supplier

        for pid, row in rows_map.items():
            if not row.get('partner_name'):
                s = Supplier.objects.filter(id=pid).only('number', 'name').first()
                if s:
                    row['partner_number'] = s.number
                    row['partner_name'] = s.name
            adv = advance_pool_total(direction='payable', supplier_id=pid, user=user)
            if adv and row['advance_amount'] == 0:
                row['advance_amount'] = adv
            row['net_amount'] = _money(row['total_amount']) - _money(row['advance_amount'])

    # 账龄档位键与 bad_debt_service.AGING_BUCKETS 对齐：期初在内部按 opening_amount 累计，
    # 对账龄消费方（坏账计提）另以 opening 暴露。两处键名不一致会静默丢掉整个期初档，
    # 表现为「应计提 610 实际只提 110」，且不报错。
    for row in rows_map.values():
        row['opening'] = row['opening_amount']

    rows = list(rows_map.values())
    if only_with_balance:
        rows = [
            r
            for r in rows
            if _money(r['total_amount']) > 0 or _money(r['advance_amount']) > 0
        ]
    rows.sort(key=lambda r: _money(r['net_amount']), reverse=True)
    return rows


def statement_rows(*, direction: str, partner_id: str, user=None) -> list[dict]:
    """简易对账单：未结项导出结构。"""
    return list_open_items(
        direction=direction,
        client_id=partner_id if direction == 'receivable' else None,
        supplier_id=partner_id if direction == 'payable' else None,
        include_advance=True,
        user=user,
    )


def preview_auto_allocation(
    *,
    direction: str,
    amount,
    client_id: Optional[str] = None,
    supplier_id: Optional[str] = None,
    user=None,
) -> dict:
    """FIFO 自动核销预览（不含预收预付行）。"""
    from core.erp.writeoff_service import plan_allocation

    items = [
        r
        for r in list_open_items(
            direction=direction,
            client_id=client_id,
            supplier_id=supplier_id,
            include_advance=False,
            user=user,
        )
        if r['item_type'] in ('sales_out', 'purchase_in', 'opening')
    ]
    # 适配 plan_allocation 字段名
    rows = [
        {
            'target_type': r['item_type'],
            'target_id': r['item_id'],
            'target_number': r['number'],
            'doc_date': r['biz_date'],
            'open_amount': r['open_amount'],
            'total_amount': r['original_amount'],
            'settled_amount': r['settled_amount'],
        }
        for r in items
    ]
    plan, remaining = plan_allocation(rows, amount)
    return {
        'plan': plan,
        'applied_amount': _money(amount) - remaining,
        'remaining_amount': remaining,
    }
