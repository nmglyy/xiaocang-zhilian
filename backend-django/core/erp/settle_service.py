# -*- coding: utf-8 -*-
"""
ERP 收付款核销服务

将付款/收款明细金额回写到采购/销售业务单据的已付/已收金额，
并在超额核销时拦截。
"""
from decimal import Decimal
from typing import Optional

from django.db import transaction
from django.db.models import Q, Sum

from common.business_exceptions import raise_business_error
from common.error_codes import ErrorCode
from core.erp.finance_audit_service import record as audit
from core.erp.finance_model import PaymentItem, ReceiptItem
from core.erp.money_utils import to_money
from core.erp.purchase_model import PurchaseIn, PurchaseOrder
from core.erp.sales_model import SalesOrder, SalesOut
from core.erp.writeoff_service import (
    create_writeoff,
    plan_allocation,
    record_from_payment,
    record_from_receipt,
    reverse_by_payment,
    reverse_by_receipt,
    unsettled_documents,
)

# target_type -> (model, 中文名, 已结金额字段)
TARGET_MODEL = {
    'sales_out': (SalesOut, '销售出库单', 'received_amount'),
    'sales_order': (SalesOrder, '销售订单', 'received_amount'),
    'purchase_in': (PurchaseIn, '采购入库单', 'paid_amount'),
    'purchase_order': (PurchaseOrder, '采购订单', 'paid_amount'),
}


def _as_money(value) -> Decimal:
    return Decimal(str(value or 0))


def _open_amount(total_amount, settled_amount) -> Decimal:
    return max(_as_money(total_amount) - _as_money(settled_amount), Decimal('0'))


def _adjust_settled_amount(model_cls, doc_id, field_name: str, delta: Decimal, label: str):
    if not doc_id or delta == 0:
        return

    doc = model_cls.objects.select_for_update().filter(id=doc_id).first()
    if not doc:
        raise_business_error(
            ErrorCode.ERP_DOCUMENT_NOT_FOUND,
            f"未找到{label}",
            status_code=404,
        )

    current = _as_money(getattr(doc, field_name))
    total = _as_money(doc.total_amount)
    new_value = current + delta

    if new_value < 0:
        raise_business_error(
            ErrorCode.ERP_WRITEOFF_EXCEEDED,
            f"{label} {doc.number} 核销冲回后已结金额将小于 0",
            data={"document_number": doc.number, "field": field_name},
        )

    if new_value > total:
        raise_business_error(
            ErrorCode.ERP_WRITEOFF_EXCEEDED,
            f"{label} {doc.number} 核销金额超出未结余额 "
            f"(未结 {_open_amount(total, current)}，本次 {delta})",
            data={
                "document_number": doc.number,
                "open_amount": str(_open_amount(total, current)),
                "writeoff_amount": str(delta),
            },
        )

    setattr(doc, field_name, new_value)
    doc.save(update_fields=[field_name, 'sys_update_datetime'])


def _refresh_sales_order_received_amounts(receipt):
    """Rebuild order receipt totals from settlements plus its remaining advance pool."""
    order_ids = set(
        str(order_id)
        for order_id in SalesOut.objects.filter(
            receipt_items__receipt=receipt,
            sales_order_id__isnull=False,
        ).values_list('sales_order_id', flat=True)
        if order_id
    )
    order_ids.update(
        str(order_id)
        for order_id in ReceiptItem.objects.filter(
            receipt=receipt,
            sales_order_id__isnull=False,
            sales_out_id__isnull=True,
        ).values_list('sales_order_id', flat=True)
        if order_id
    )
    _recompute_sales_order_received_amounts(order_ids)


def _recompute_sales_order_received_amounts(order_ids):
    from core.erp.arap_model import AdvanceBalance

    for order_id in {str(value) for value in order_ids if value}:
        shipment_total = SalesOut.objects.filter(
            sales_order_id=order_id,
            is_deleted=False,
        ).aggregate(amount=Sum('received_amount'))['amount'] or Decimal('0')
        advance_total = AdvanceBalance.objects.filter(
            direction='advance_receipt',
            sales_order_id=order_id,
            is_deleted=False,
        ).aggregate(amount=Sum('amount'))['amount'] or Decimal('0')
        total = shipment_total + advance_total
        SalesOrder.objects.filter(id=order_id).update(received_amount=total)


def _refresh_purchase_order_paid_amounts(payment):
    """Rebuild order payment totals from settlements plus remaining advance pool."""
    order_ids = set(
        str(order_id)
        for order_id in PurchaseIn.objects.filter(
            payment_items__payment=payment,
            purchase_order_id__isnull=False,
        ).values_list('purchase_order_id', flat=True)
        if order_id
    )
    order_ids.update(
        str(order_id)
        for order_id in PaymentItem.objects.filter(
            payment=payment,
            purchase_order_id__isnull=False,
            purchase_in_id__isnull=True,
        ).values_list('purchase_order_id', flat=True)
        if order_id
    )
    _recompute_purchase_order_paid_amounts(order_ids)


def _recompute_purchase_order_paid_amounts(order_ids):
    from core.erp.arap_model import AdvanceBalance

    for order_id in {str(value) for value in order_ids if value}:
        inbound_total = PurchaseIn.objects.filter(
            purchase_order_id=order_id,
            is_deleted=False,
        ).aggregate(amount=Sum('paid_amount'))['amount'] or Decimal('0')
        advance_total = AdvanceBalance.objects.filter(
            direction='advance_payment',
            purchase_order_id=order_id,
            is_deleted=False,
        ).aggregate(amount=Sum('amount'))['amount'] or Decimal('0')
        PurchaseOrder.objects.filter(id=order_id).update(
            paid_amount=inbound_total + advance_total
        )


def _item_settle_type(item, *, is_receipt: bool) -> str:
    from core.erp.arap_service import resolve_payment_settle_type, resolve_receipt_settle_type

    if isinstance(item, dict):
        explicit = (item.get('settle_type') or '').strip()
        if is_receipt and explicit in ('sales_out', 'opening', 'advance'):
            return explicit
        if (not is_receipt) and explicit in ('purchase_in', 'opening', 'advance'):
            return explicit
        if is_receipt:
            if item.get('sales_out_id'):
                return 'sales_out'
            return 'advance'
        if item.get('purchase_in_id'):
            return 'purchase_in'
        return 'advance'
    return resolve_receipt_settle_type(item) if is_receipt else resolve_payment_settle_type(item)


def _resolve_payment_target(item) -> tuple[str | None, str | None]:
    """贸易一体：仅入库/期初；订单不再作为核销目标。"""
    kind = _item_settle_type(item, is_receipt=False)
    if kind == 'purchase_in':
        purchase_in_id = getattr(item, 'purchase_in_id', None) or (
            item.get('purchase_in_id') if isinstance(item, dict) else None
        )
        return ('purchase_in', str(purchase_in_id)) if purchase_in_id else (None, None)
    if kind == 'opening':
        # target_id 在 apply 时用供应商 id
        return 'opening', None
    return None, None


def _resolve_receipt_target(item) -> tuple[str | None, str | None]:
    """贸易一体：仅出库/期初；订单不再作为核销目标。"""
    kind = _item_settle_type(item, is_receipt=True)
    if kind == 'sales_out':
        sales_out_id = getattr(item, 'sales_out_id', None) or (
            item.get('sales_out_id') if isinstance(item, dict) else None
        )
        return ('sales_out', str(sales_out_id)) if sales_out_id else (None, None)
    if kind == 'opening':
        return 'opening', None
    return None, None


def _item_amount(item) -> Decimal:
    if isinstance(item, dict):
        return _as_money(item.get('amount'))
    return _as_money(getattr(item, 'amount', 0))


def validate_payment_writeoff_items(items, exclude_payment_id: str | None = None):
    """创建/更新付款单时校验：入库不超额；期初/预付放行。"""
    from core.erp.arap_service import opening_open_amount

    pending_in: dict[str, Decimal] = {}
    opening_amt = Decimal('0')
    _ = exclude_payment_id

    for item in items:
        amount = _item_amount(item)
        if amount <= 0:
            raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, "付款明细金额必须大于 0")
        kind = _item_settle_type(item, is_receipt=False)
        if kind == 'purchase_in':
            _, target_id = _resolve_payment_target(item)
            if not target_id:
                raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, "采购入库核销请选择入库单")
            pending_in[target_id] = pending_in.get(target_id, Decimal('0')) + amount
        elif kind == 'opening':
            opening_amt += amount

    from core.erp.arap_service import purchase_in_open_amount

    for target_id, amount in pending_in.items():
        doc = PurchaseIn.objects.filter(id=target_id).first()
        if not doc:
            raise_business_error(ErrorCode.ERP_DOCUMENT_NOT_FOUND, "未找到采购入库单", status_code=404)
        open_amount = purchase_in_open_amount(doc)
        if amount > open_amount:
            raise_business_error(
                ErrorCode.ERP_WRITEOFF_EXCEEDED,
                f"采购入库单 {doc.number} 付款金额超出待付余额 {open_amount}",
                data={
                    "document_number": doc.number,
                    "open_amount": str(open_amount),
                    "writeoff_amount": str(amount),
                },
            )

    if opening_amt > 0:
        # 期初校验需要供应商，创建时可能在外层带 supplier_id；此处仅防负值
        pass


def validate_receipt_writeoff_items(items, exclude_receipt_id: str | None = None):
    """创建/更新收款单时校验：出库不超额；期初/预收放行。"""
    pending_out: dict[str, Decimal] = {}
    _ = exclude_receipt_id

    for item in items:
        amount = _item_amount(item)
        if amount <= 0:
            raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, "收款明细金额必须大于 0")
        kind = _item_settle_type(item, is_receipt=True)
        if kind == 'sales_out':
            _, target_id = _resolve_receipt_target(item)
            if not target_id:
                raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, "销售出库核销请选择出库单")
            pending_out[target_id] = pending_out.get(target_id, Decimal('0')) + amount

    from core.erp.arap_service import sales_out_open_amount

    for target_id, amount in pending_out.items():
        doc = SalesOut.objects.filter(id=target_id).first()
        if not doc:
            raise_business_error(ErrorCode.ERP_DOCUMENT_NOT_FOUND, "未找到销售出库单", status_code=404)
        open_amount = sales_out_open_amount(doc)
        if amount > open_amount:
            raise_business_error(
                ErrorCode.ERP_WRITEOFF_EXCEEDED,
                f"销售出库单 {doc.number} 收款金额超出待收余额 {open_amount}",
                data={
                    "document_number": doc.number,
                    "open_amount": str(open_amount),
                    "writeoff_amount": str(amount),
                },
            )


def validate_payment_reservations(payment) -> None:
    """Reserve supplier balances when a payment is approved, before execution."""
    from core.erp.arap_service import opening_open_amount
    from core.erp.base_model import Supplier

    items = list(payment.items.filter(is_deleted=False))
    by_inbound: dict[str, Decimal] = {}
    opening_amount = Decimal('0')
    for item in items:
        kind = _item_settle_type(item, is_receipt=False)
        if kind == 'purchase_in' and item.purchase_in_id:
            key = str(item.purchase_in_id)
            by_inbound[key] = by_inbound.get(key, Decimal('0')) + _as_money(item.amount)
        elif kind == 'opening':
            opening_amount += _as_money(item.amount)

    for target_id, current_amount in sorted(by_inbound.items()):
        doc = PurchaseIn.objects.select_for_update().filter(id=target_id).first()
        if not doc:
            raise_business_error(ErrorCode.ERP_DOCUMENT_NOT_FOUND, '采购入库单不存在', status_code=404)
        reserved = sum(
            (_as_money(row.amount) for row in PaymentItem.objects.filter(
                Q(settle_type='purchase_in') | Q(settle_type='', purchase_in_id__isnull=False),
                purchase_in_id=target_id, payment__status='approved', is_deleted=False,
            ).exclude(payment_id=payment.id)),
            Decimal('0'),
        )
        from core.erp.arap_service import purchase_in_open_amount

        if current_amount + reserved > purchase_in_open_amount(doc):
            raise_business_error(
                ErrorCode.ERP_WRITEOFF_EXCEEDED,
                f'采购入库单 {doc.number} 的待审核付款已占用余额，请调整付款明细',
            )

    if opening_amount > 0 and payment.supplier_id:
        supplier = Supplier.objects.select_for_update().filter(id=payment.supplier_id).first()
        if not supplier:
            raise_business_error(ErrorCode.ERP_DOCUMENT_NOT_FOUND, '供应商不存在', status_code=404)
        from core.erp.finance_model import PaymentItem
        reserved = sum(
            (_as_money(row.amount) for row in PaymentItem.objects.filter(
                payment__supplier_id=payment.supplier_id,
                payment__status='approved', settle_type='opening', is_deleted=False,
            ).exclude(payment_id=payment.id)),
            Decimal('0'),
        )
        open_amount = opening_open_amount(
            direction='payable', partner_id=str(supplier.id),
            initial=supplier.initial_arrears_amount,
        )
        if opening_amount + reserved > open_amount:
            raise_business_error(ErrorCode.ERP_WRITEOFF_EXCEEDED, '供应商期初余额已被其他待执行付款占用')


def validate_receipt_reservations(receipt) -> None:
    """Reserve customer balances when a receipt is approved, before execution."""
    from core.erp.arap_service import opening_open_amount
    from core.erp.base_model import Client

    items = list(receipt.items.filter(is_deleted=False))
    by_outbound: dict[str, Decimal] = {}
    opening_amount = Decimal('0')
    for item in items:
        kind = _item_settle_type(item, is_receipt=True)
        if kind == 'sales_out' and item.sales_out_id:
            key = str(item.sales_out_id)
            by_outbound[key] = by_outbound.get(key, Decimal('0')) + _as_money(item.amount)
        elif kind == 'opening':
            opening_amount += _as_money(item.amount)

    for target_id, current_amount in sorted(by_outbound.items()):
        doc = SalesOut.objects.select_for_update().filter(id=target_id).first()
        if not doc:
            raise_business_error(ErrorCode.ERP_DOCUMENT_NOT_FOUND, '销售出库单不存在', status_code=404)
        reserved = sum(
            (_as_money(row.amount) for row in ReceiptItem.objects.filter(
                Q(settle_type='sales_out') | Q(settle_type='', sales_out_id__isnull=False),
                sales_out_id=target_id, receipt__status='approved', is_deleted=False,
            ).exclude(receipt_id=receipt.id)),
            Decimal('0'),
        )
        if current_amount + reserved > _open_amount(doc.total_amount, doc.received_amount):
            raise_business_error(
                ErrorCode.ERP_WRITEOFF_EXCEEDED,
                f'销售出库单 {doc.number} 的待审核收款已占用余额，请调整收款明细',
            )

    if opening_amount > 0 and receipt.client_id:
        client = Client.objects.select_for_update().filter(id=receipt.client_id).first()
        if not client:
            raise_business_error(ErrorCode.ERP_DOCUMENT_NOT_FOUND, '客户不存在', status_code=404)
        reserved = sum(
            (_as_money(row.amount) for row in ReceiptItem.objects.filter(
                receipt__client_id=receipt.client_id,
                receipt__status='approved', settle_type='opening', is_deleted=False,
            ).exclude(receipt_id=receipt.id)),
            Decimal('0'),
        )
        open_amount = opening_open_amount(
            direction='receivable', partner_id=str(client.id),
            initial=client.initial_arrears_amount,
        )
        if opening_amount + reserved > open_amount:
            raise_business_error(ErrorCode.ERP_WRITEOFF_EXCEEDED, '客户期初余额已被其他待执行收款占用')


def apply_payment_document_writeoff(payment, reverse: bool = False, *, request=None):
    """付款完成：回写入库已付 / 期初核销 / 入预付池。"""
    from core.erp.arap_service import (
        opening_open_amount,
        sync_advances_from_payment,
    )
    from core.erp.writeoff_service import create_writeoff

    sign = Decimal('-1') if reverse else Decimal('1')
    if reverse:
        reverse_by_payment(payment, request=request)
        sync_advances_from_payment(payment, reverse=True, request=request)
        # 冲回入库已付（按明细反向）
        for item in payment.items.all():
            amount = _as_money(item.amount) * sign
            kind = _item_settle_type(item, is_receipt=False)
            if kind == 'purchase_in' and item.purchase_in_id:
                _adjust_settled_amount(
                    PurchaseIn, str(item.purchase_in_id), 'paid_amount', amount, '采购入库单'
                )
        return

    for item in payment.items.all():
        amount = _as_money(item.amount)
        kind = _item_settle_type(item, is_receipt=False)
        if kind == 'purchase_in' and item.purchase_in_id:
            _adjust_settled_amount(
                PurchaseIn, str(item.purchase_in_id), 'paid_amount', amount, '采购入库单'
            )
            create_writeoff(
                direction='payable',
                amount=amount,
                writeoff_date=payment.payment_date,
                target_type='purchase_in',
                target_id=str(item.purchase_in_id),
                target_number=getattr(item.purchase_in, 'number', '') or '',
                supplier_id=str(payment.supplier_id) if payment.supplier_id else None,
                payment_id=str(payment.id),
                operator='',
                remark=getattr(item, 'remark', None) or '',
                creator=getattr(payment, 'sys_creator', None),
            )
        elif kind == 'opening':
            partner_id = str(payment.supplier_id)
            open_amt = opening_open_amount(
                direction='payable',
                partner_id=partner_id,
                initial=getattr(payment.supplier, 'initial_arrears_amount', 0),
            )
            if amount > open_amt:
                raise_business_error(
                    ErrorCode.ERP_WRITEOFF_EXCEEDED,
                    f'期初往来付款超出未核销余额 {open_amt}',
                )
            create_writeoff(
                direction='payable',
                amount=amount,
                writeoff_date=payment.payment_date,
                target_type='opening',
                target_id=partner_id,
                target_number='期初往来',
                supplier_id=partner_id,
                payment_id=str(payment.id),
                operator='',
                remark=getattr(item, 'remark', None) or '',
                creator=getattr(payment, 'sys_creator', None),
            )
    sync_advances_from_payment(payment, reverse=False, request=request)


def apply_receipt_document_writeoff(receipt, reverse: bool = False, *, request=None):
    """收款完成：回写出库已收 / 期初核销 / 入预收池。"""
    from core.erp.arap_service import (
        opening_open_amount,
        sync_advances_from_receipt,
    )
    from core.erp.writeoff_service import create_writeoff

    sign = Decimal('-1') if reverse else Decimal('1')
    if reverse:
        reverse_by_receipt(receipt, request=request)
        sync_advances_from_receipt(receipt, reverse=True, request=request)
        for item in receipt.items.all():
            amount = _as_money(item.amount) * sign
            kind = _item_settle_type(item, is_receipt=True)
            if kind == 'sales_out' and item.sales_out_id:
                _adjust_settled_amount(
                    SalesOut, str(item.sales_out_id), 'received_amount', amount, '销售出库单'
                )
        return

    for item in receipt.items.all():
        amount = _as_money(item.amount)
        kind = _item_settle_type(item, is_receipt=True)
        if kind == 'sales_out' and item.sales_out_id:
            _adjust_settled_amount(
                SalesOut, str(item.sales_out_id), 'received_amount', amount, '销售出库单'
            )
            create_writeoff(
                direction='receivable',
                amount=amount,
                writeoff_date=receipt.receipt_date,
                target_type='sales_out',
                target_id=str(item.sales_out_id),
                target_number=getattr(item.sales_out, 'number', '') or '',
                client_id=str(receipt.client_id) if receipt.client_id else None,
                receipt_id=str(receipt.id),
                operator='',
                remark=getattr(item, 'remark', None) or '',
                creator=getattr(receipt, 'sys_creator', None),
            )
        elif kind == 'opening':
            partner_id = str(receipt.client_id)
            open_amt = opening_open_amount(
                direction='receivable',
                partner_id=partner_id,
                initial=getattr(receipt.client, 'initial_arrears_amount', 0),
            )
            if amount > open_amt:
                raise_business_error(
                    ErrorCode.ERP_WRITEOFF_EXCEEDED,
                    f'期初往来收款超出未核销余额 {open_amt}',
                )
            create_writeoff(
                direction='receivable',
                amount=amount,
                writeoff_date=receipt.receipt_date,
                target_type='opening',
                target_id=partner_id,
                target_number='期初往来',
                client_id=partner_id,
                receipt_id=str(receipt.id),
                operator='',
                remark=getattr(item, 'remark', None) or '',
                creator=getattr(receipt, 'sys_creator', None),
            )
    sync_advances_from_receipt(receipt, reverse=False, request=request)


def sync_payment_writeoff_by_status(
    payment, old_status: str, new_status: str, *, request=None
):
    if old_status != 'completed' and new_status == 'completed':
        apply_payment_document_writeoff(payment, reverse=False, request=request)
    elif old_status == 'completed' and new_status != 'completed':
        apply_payment_document_writeoff(payment, reverse=True, request=request)
    _refresh_purchase_order_paid_amounts(payment)


def sync_receipt_writeoff_by_status(
    receipt, old_status: str, new_status: str, *, request=None
):
    if old_status != 'completed' and new_status == 'completed':
        apply_receipt_document_writeoff(receipt, reverse=False, request=request)
        # CRM 催收闭环：欠款清零自动关单
        try:
            client_id = getattr(receipt, 'client_id', None)
            if client_id:
                from core.crm.crm_collection_service import sync_collection_after_receipt

                sync_collection_after_receipt(
                    str(client_id),
                    receipt_no=getattr(receipt, 'number', None),
                )
        except Exception:
            pass
    elif old_status == 'completed' and new_status != 'completed':
        apply_receipt_document_writeoff(receipt, reverse=True, request=request)
    _refresh_sales_order_received_amounts(receipt)


@transaction.atomic
def auto_writeoff(
    *,
    direction: str,
    amount,
    writeoff_date,
    client_id: Optional[str] = None,
    supplier_id: Optional[str] = None,
    receipt_id: Optional[str] = None,
    payment_id: Optional[str] = None,
    operator: str = '',
    creator=None,
    request=None,
) -> dict:
    """
    FIN-P1-01 自动核销：按单据日期由早到晚占用未结余额，
    回写业务单据已结金额的同时落核销记录（两步在同一事务内）。
    FIN-P1-07：核销动作写入财务审计日志。
    """
    if direction not in ('receivable', 'payable'):
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '往来方向只能是 receivable / payable')

    amount = to_money(amount)
    if amount <= 0:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '核销金额必须大于 0')

    if bool(receipt_id) == bool(payment_id):
        raise_business_error(
            ErrorCode.COMMON_VALIDATION_ERROR,
            '自动核销必须且只能指定一张已完成的收款单或付款单作为资金来源',
        )

    from core.erp.arap_model import AdvanceBalance
    from core.erp.finance_model import Payment, Receipt
    from core.erp.arap_service import apply_advance
    from core.erp.writeoff_model import WriteOff
    from common.data_scope import assert_object_in_scope

    if receipt_id:
        if direction != 'receivable':
            raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '收款单只能用于应收核销')
        source = Receipt.objects.select_for_update().filter(
            id=receipt_id, is_deleted=False
        ).first()
        if not source or source.status != 'completed':
            raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '资金来源收款单不存在或尚未完成')
        if client_id and str(source.client_id) != str(client_id):
            raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '收款单客户与核销客户不一致')
        client_id = str(source.client_id)
        source_advances = list(AdvanceBalance.objects.select_for_update().filter(
            source_receipt_id=source.id, direction='advance_receipt',
            is_deleted=False, amount__gt=0,
        ).order_by('advance_date', 'sys_create_datetime'))
        if request is not None and getattr(request, 'auth', None):
            assert_object_in_scope(source, request.auth, 'receipt')
    else:
        if direction != 'payable':
            raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '付款单只能用于应付核销')
        source = Payment.objects.select_for_update().filter(
            id=payment_id, is_deleted=False
        ).first()
        if not source or source.status != 'completed':
            raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '资金来源付款单不存在或尚未完成')
        if supplier_id and str(source.supplier_id) != str(supplier_id):
            raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '付款单供应商与核销供应商不一致')
        supplier_id = str(source.supplier_id)
        source_advances = list(AdvanceBalance.objects.select_for_update().filter(
            source_payment_id=source.id, direction='advance_payment',
            is_deleted=False, amount__gt=0,
        ).order_by('advance_date', 'sys_create_datetime'))
        if request is not None and getattr(request, 'auth', None):
            assert_object_in_scope(source, request.auth, 'payment')

    available = sum((_as_money(row.amount) for row in source_advances), Decimal('0'))
    if available <= 0:
        raise_business_error(
            ErrorCode.COMMON_VALIDATION_ERROR,
            '该收付款单没有可用预收/预付余额；已核销资金不能重复用于自动核销',
        )

    rows = unsettled_documents(
        direction=direction, client_id=client_id, supplier_id=supplier_id,
        user=getattr(request, 'auth', None) if request is not None else None,
    )
    planned_amount = min(amount, available)
    plan, remaining = plan_allocation(rows, planned_amount)
    if not plan:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '该往来单位没有可核销的未结单据')

    # Route every allocation through the same advance-application batch that
    # reduces source prepayment, records exact allocations and posts the GL voucher.
    pending_plan = [{'item': row, 'remaining': _as_money(row['amount'])} for row in plan]
    plan_index = 0
    source_left_total = min(planned_amount, sum((_as_money(row['amount']) for row in plan), Decimal('0')))
    created_ids = []
    for advance in source_advances:
        if source_left_total <= 0:
            break
        source_take = min(_as_money(advance.amount), source_left_total)
        source_left = source_take
        applications = []
        while source_left > 0 and plan_index < len(pending_plan):
            target = pending_plan[plan_index]
            take = min(source_left, target['remaining'])
            if take > 0:
                applications.append({
                    'target_type': target['item']['target_type'],
                    'target_id': target['item']['target_id'],
                    'amount': take,
                })
                target['remaining'] -= take
                source_left -= take
            if target['remaining'] <= 0:
                plan_index += 1
        if applications:
            result = apply_advance(
                direction=direction,
                apply_date=writeoff_date,
                applications=applications,
                client_id=client_id,
                supplier_id=supplier_id,
                advance_id=str(advance.id),
                operator=operator,
                creator=creator,
                request=request,
            )
            created_ids.extend(result['writeoff_ids'])
            source_left_total -= source_take - source_left

    created = list(WriteOff.objects.filter(id__in=created_ids).order_by('sys_create_datetime'))

    applied_amount = to_money(sum((_as_money(w.amount) for w in created), Decimal('0')))
    remaining = to_money(amount - applied_amount)
    audit(
        biz_type='writeoff',
        action='writeoff',
        biz_id=str(client_id or supplier_id or ''),
        biz_number=f'自动核销-{writeoff_date}',
        period_year=writeoff_date.year,
        period_month=writeoff_date.month,
        snapshot_after={
            'direction': direction,
            'request_amount': str(amount),
            'applied_amount': str(applied_amount),
            'remaining_amount': str(remaining),
            'writeoffs': [
                {'number': w.number, 'target_number': w.target_number, 'amount': str(w.amount)}
                for w in created
            ],
        },
        request=request,
        operator=operator,
        remark=f'自动核销 {applied_amount}',
    )
    return {
        'direction': direction,
        'request_amount': amount,
        'applied_amount': applied_amount,
        'remaining_amount': remaining,
        'writeoffs': [
            {
                'id': str(w.id),
                'number': w.number,
                'target_type': w.target_type,
                'target_number': w.target_number,
                'amount': w.amount,
            }
            for w in created
        ],
    }
