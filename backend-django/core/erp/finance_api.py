#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
ERP财务管理模块 API
"""
import logging
from decimal import Decimal
from typing import List

from django.db import transaction
from django.db.models import Sum
from django.shortcuts import get_object_or_404
from ninja import Query, Router
from ninja.pagination import paginate

from common.business_exceptions import raise_business_error
from common.data_scope import apply_data_scope, assert_object_in_scope
from common.error_codes import ErrorCode
from common.fu_crud import delete, retrieve
from common.fu_pagination import MyPagination
from common.fu_schema import response_success
from core.erp.scope_utils import apply_owner_defaults
from core.erp.base_model import Account, Client, Supplier
from core.erp.common_schema import StatusUpdateSchema
from core.erp.budget_control import check_budget_allows
from core.erp.project_policy import assert_doc_project_required
from core.erp.status_service import (
    APPROVAL_TRANSITIONS,
    sync_accounting_status_effect,
    validate_status_transition,
)
from core.erp.settle_service import (
    sync_payment_writeoff_by_status,
    sync_receipt_writeoff_by_status,
    validate_payment_writeoff_items,
    validate_receipt_writeoff_items,
    validate_payment_reservations,
    validate_receipt_reservations,
)
from core.erp.finance_model import (
    AccountTransfer,
    Charge,
    Payment,
    PaymentItem,
    Receipt,
    ReceiptItem,
)
from core.erp.finance_schema import (
    AccountTransferFilters,
    AccountTransferSchemaIn,
    AccountTransferSchemaOut,
    ChargeFilters,
    ChargeSchemaIn,
    ChargeSchemaOut,
    PaymentDetailSchema,
    PaymentFilters,
    PaymentSchemaIn,
    PaymentSchemaOut,
    ReceiptDetailSchema,
    ReceiptFilters,
    ReceiptSchemaIn,
    ReceiptSchemaOut,
    ReceivablePayableSchema,
)
from core.erp.purchase_model import PurchaseIn, PurchaseOrder
from core.erp.sales_model import SalesOrder, SalesOut

logger = logging.getLogger(__name__)
router = Router()


def _build_payment_item_payload(item_data) -> dict:
    payload = item_data.dict(exclude_none=True)
    purchase_order_number = payload.pop('purchase_order_number', None)
    purchase_in_number = payload.pop('purchase_in_number', None)

    if not payload.get('purchase_order_id') and purchase_order_number:
        order = PurchaseOrder.objects.filter(number=purchase_order_number).first()
        if not order:
            raise_business_error(ErrorCode.ERP_DOCUMENT_NOT_FOUND, f"未找到采购订单: {purchase_order_number}", status_code=404)
        payload['purchase_order_id'] = order.id

    if not payload.get('purchase_in_id') and purchase_in_number:
        purchase_in = PurchaseIn.objects.filter(number=purchase_in_number).first()
        if not purchase_in:
            raise_business_error(ErrorCode.ERP_DOCUMENT_NOT_FOUND, f"未找到采购入库单: {purchase_in_number}", status_code=404)
        payload['purchase_in_id'] = purchase_in.id

    return payload


def _build_receipt_item_payload(item_data) -> dict:
    payload = item_data.dict(exclude_none=True)
    sales_order_number = payload.pop('sales_order_number', None)
    sales_out_number = payload.pop('sales_out_number', None)

    if not payload.get('sales_order_id') and sales_order_number:
        sales_order = SalesOrder.objects.filter(number=sales_order_number).first()
        if not sales_order:
            raise_business_error(ErrorCode.ERP_DOCUMENT_NOT_FOUND, f"未找到销售订单: {sales_order_number}", status_code=404)
        payload['sales_order_id'] = sales_order.id

    if not payload.get('sales_out_id') and sales_out_number:
        sales_out = SalesOut.objects.filter(number=sales_out_number).first()
        if not sales_out:
            raise_business_error(ErrorCode.ERP_DOCUMENT_NOT_FOUND, f"未找到销售出库单: {sales_out_number}", status_code=404)
        payload['sales_out_id'] = sales_out.id

    return payload


def _validate_settlement_partners(header: dict, items: list[dict], *, is_receipt: bool, user) -> None:
    """Keep payment/receipt header partner aligned with every linked source."""
    source_model = SalesOut if is_receipt else PurchaseIn
    source_key = 'sales_out_id' if is_receipt else 'purchase_in_id'
    order_model = SalesOrder if is_receipt else PurchaseOrder
    order_key = 'sales_order_id' if is_receipt else 'purchase_order_id'
    partner_key = 'client_id' if is_receipt else 'supplier_id'
    resource = 'sales_out' if is_receipt else 'purchase_in'
    order_resource = 'sales_order' if is_receipt else 'purchase_order'
    partner_id = header.get(partner_key)
    label = '客户' if is_receipt else '供应商'

    for item in items:
        source_id = item.get(source_key)
        if source_id:
            source = source_model.objects.filter(id=source_id, is_deleted=False).first()
            if not source:
                raise_business_error(ErrorCode.ERP_DOCUMENT_NOT_FOUND, '核销来源单据不存在', status_code=404)
            assert_object_in_scope(source, user, resource)
            source_partner_id = source.client_id if is_receipt else source.supplier_id
            if str(source_partner_id or '') != str(partner_id or ''):
                raise_business_error(
                    ErrorCode.COMMON_VALIDATION_ERROR,
                    f'{label}单据与核销来源单据的{label}不一致',
                )

        order_id = item.get(order_key)
        if order_id:
            order = order_model.objects.filter(id=order_id, is_deleted=False).first()
            if not order:
                raise_business_error(ErrorCode.ERP_DOCUMENT_NOT_FOUND, '关联业务订单不存在', status_code=404)
            assert_object_in_scope(order, user, order_resource)
            order_partner_id = order.client_id if is_receipt else order.supplier_id
            if str(order_partner_id or '') != str(partner_id or ''):
                raise_business_error(
                    ErrorCode.COMMON_VALIDATION_ERROR,
                    f'{label}单据与关联业务订单的{label}不一致',
                )
            # S120/审计#20：行内同时挂出库/入库单与订单时校验从属一致——
            # 出库单必须属于该订单，否则 A 订单的钱核到 B 订单的出库上，
            # settle_service 回算按 SalesOut.sales_order_id 归属会错账
            if source_id:
                src_order_id = (
                    source.sales_order_id if is_receipt else source.purchase_order_id
                )
                if str(src_order_id or '') != str(order_id):
                    raise_business_error(
                        ErrorCode.COMMON_VALIDATION_ERROR,
                        f'明细行的{label}单据不属于所关联的订单：'
                        '请确认订单与出库/入库单的从属关系',
                    )


def _inherit_settlement_dimensions(header: dict, items: list[dict], *, is_receipt: bool) -> dict:
    """Inherit project/department from source documents and reject mixed dimensions."""
    source_model = SalesOut if is_receipt else PurchaseIn
    source_key = 'sales_out_id' if is_receipt else 'purchase_in_id'
    order_model = SalesOrder if is_receipt else PurchaseOrder
    order_key = 'sales_order_id' if is_receipt else 'purchase_order_id'
    source_ids, order_ids = set(), set()
    for item in items:
        if item.get(source_key):
            source_ids.add(str(item[source_key]))
        if item.get(order_key):
            order_ids.add(str(item[order_key]))

    if not source_ids and not order_ids:
        return header

    rows = list(source_model.objects.filter(id__in=source_ids).values(
        'project_id', 'project_name', 'dept_id'
    ))
    rows.extend(order_model.objects.filter(id__in=order_ids).values(
        'project_id', 'project_name', 'dept_id'
    ))
    for field in ('project_id', 'dept_id'):
        values = {str(row[field]) for row in rows if row.get(field)}
        if len(values) > 1:
            raise_business_error(
                ErrorCode.COMMON_VALIDATION_ERROR,
                '一张收付款单不能关联多个项目或部门，请拆分单据',
            )
        inherited = next(iter(values), None)
        current = header.get(field)
        if current and inherited and str(current) != inherited:
            raise_business_error(
                ErrorCode.COMMON_VALIDATION_ERROR,
                '收付款单项目/部门必须与核销来源单一致',
            )
        if not current and inherited:
            header[field] = inherited

    if not header.get('project_name') and header.get('project_id'):
        header['project_name'] = next(
            (row['project_name'] for row in rows if row.get('project_id') and
             str(row['project_id']) == str(header['project_id']) and row.get('project_name')),
            None,
        )
    return header


def _sync_payment_status_side_effects(
    payment: Payment, old_status: str, new_status: str, *, request=None
):
    # 先核销业务单据，超额时直接失败，避免账户余额已变动
    sync_payment_writeoff_by_status(payment, old_status, new_status, request=request)
    sync_accounting_status_effect(
        payment,
        old_status,
        new_status,
        amount_field='total_amount',
        settled_field='paid_amount',
        direction='out',
    )
    from core.erp.ledger_service import sync_payment_voucher
    sync_payment_voucher(payment, old_status, new_status)


def _sync_receipt_status_side_effects(
    receipt: Receipt, old_status: str, new_status: str, *, request=None
):
    sync_receipt_writeoff_by_status(receipt, old_status, new_status, request=request)
    sync_accounting_status_effect(
        receipt,
        old_status,
        new_status,
        amount_field='total_amount',
        settled_field='received_amount',
        direction='in',
    )
    from core.erp.ledger_service import sync_receipt_voucher
    sync_receipt_voucher(receipt, old_status, new_status)
    # 回写项目收款计划已收金额
    from core.erp.receipt_plan_service import sync_receipt_plans_from_receipt

    sync_receipt_plans_from_receipt(receipt)


def _sync_charge_status_side_effects(charge: Charge, old_status: str, new_status: str):
    sync_accounting_status_effect(
        charge,
        old_status,
        new_status,
        amount_field='amount',
        direction='in' if charge.type == 'income' else 'out',
    )
    from core.erp.ledger_service import sync_charge_voucher
    sync_charge_voucher(charge, old_status, new_status)


# ==================== 付款单 API ====================

@router.post("/payment", response=PaymentDetailSchema, summary="创建付款单")
def create_payment(request, data: PaymentSchemaIn):
    with transaction.atomic():
        item_payloads = [_build_payment_item_payload(item_data) for item_data in data.items]
        validate_payment_writeoff_items(item_payloads)

        header = data.dict(exclude={'items'})
        _validate_settlement_partners(header, item_payloads, is_receipt=False, user=request.auth)
        header = _inherit_settlement_dimensions(header, item_payloads, is_receipt=False)
        payment = Payment(**apply_owner_defaults(header, request.auth))
        payment.sys_creator = request.auth
        payment.save()

        total_amount = Decimal('0')
        for payload in item_payloads:
            item = PaymentItem(payment=payment, **payload)
            item.save()
            total_amount += item.amount

        payment.total_amount = total_amount
        payment.save(update_fields=['total_amount', 'sys_update_datetime'])

    return payment


@router.delete("/payment/{payment_id}", response=PaymentSchemaOut, summary="删除付款单")
def delete_payment(request, payment_id: str):
    payment = get_object_or_404(Payment, id=payment_id)
    assert_object_in_scope(payment, request.auth, "payment")
    if payment.status not in ['draft', 'cancelled']:
        raise_business_error(ErrorCode.ERP_DELETE_STATUS_FORBIDDEN, "只能删除草稿或已取消状态的付款单")
    return delete(payment_id, Payment)


@router.put("/payment/{payment_id}", response=PaymentDetailSchema, summary="更新付款单")
def update_payment(request, payment_id: str, data: PaymentSchemaIn):
    with transaction.atomic():
        payment = get_object_or_404(Payment.objects.select_for_update(), id=payment_id)
        assert_object_in_scope(payment, request.auth, "payment")
        if payment.status not in ['draft', 'pending']:
            raise_business_error(ErrorCode.ERP_UPDATE_STATUS_FORBIDDEN, "只能修改草稿或待审核状态的付款单")

        item_payloads = [_build_payment_item_payload(item_data) for item_data in data.items]
        validate_payment_writeoff_items(item_payloads, exclude_payment_id=str(payment.id))

        header = _inherit_settlement_dimensions(data.dict(exclude={'items'}), item_payloads, is_receipt=False)
        _validate_settlement_partners(header, item_payloads, is_receipt=False, user=request.auth)
        for field, value in header.items():
            setattr(payment, field, value)
        payment.sys_modifier = request.auth
        payment.save()

        payment.items.all().delete()
        total_amount = Decimal('0')
        for payload in item_payloads:
            item = PaymentItem(payment=payment, **payload)
            item.save()
            total_amount += item.amount

        payment.total_amount = total_amount
        payment.save(update_fields=['number', 'supplier_id', 'account_id', 'charge_item_id', 'payment_date', 'remark', 'total_amount', 'sys_modifier', 'sys_update_datetime'])

    return payment


@router.get("/payment", response=List[PaymentSchemaOut], summary="获取付款单列表")
@paginate(MyPagination)
def list_payment(request, filters: PaymentFilters = Query(...)):
    qs = apply_data_scope(retrieve(request, Payment, filters), request.auth, "payment")
    return qs.select_related('supplier', 'account', 'charge_item', 'dept')


@router.get("/payment/{payment_id}", response=PaymentDetailSchema, summary="获取付款单详情")
def get_payment(request, payment_id: str):
    payment = get_object_or_404(
        Payment.objects.select_related('supplier', 'account', 'charge_item', 'dept').prefetch_related('items__purchase_order', 'items__purchase_in'),
        id=payment_id
    )
    assert_object_in_scope(payment, request.auth, "payment")
    return payment


@router.put("/payment/{payment_id}/status", summary="更新付款单状态")
def update_payment_status(request, payment_id: str, data: StatusUpdateSchema):
    valid_statuses = [s[0] for s in Payment.STATUS_CHOICES]
    if data.status not in valid_statuses:
        raise_business_error(
            ErrorCode.ERP_INVALID_STATUS,
            f"无效的状态，可选值: {', '.join(valid_statuses)}",
            data={"valid_statuses": valid_statuses},
        )

    with transaction.atomic():
        payment = get_object_or_404(Payment.objects.select_for_update(), id=payment_id)
        assert_object_in_scope(payment, request.auth, "payment")
        old_status = payment.status
        validate_status_transition(old_status, data.status, APPROVAL_TRANSITIONS, '付款单')
        if old_status != 'approved' and data.status == 'approved':
            validate_payment_reservations(payment)
        assert_doc_project_required(payment, doc_label='付款单', new_status=data.status)
        budget_warn = check_budget_allows(
            accounting_project_id=payment.project_id,
            doc_label='付款单',
            new_status=data.status,
            old_status=old_status,
            occupy_kind='payment',
            doc=payment,
        )
        payment.status = data.status
        payment.sys_modifier = request.auth
        _sync_payment_status_side_effects(payment, old_status, data.status, request=request)

    msg = f"付款单状态已更新为: {dict(Payment.STATUS_CHOICES).get(payment.status)}"
    if budget_warn:
        msg = f"{msg}；{budget_warn}"
    return response_success(msg)


# ==================== 收款单 API ====================

@router.post("/receipt", response=ReceiptDetailSchema, summary="创建收款单")
def create_receipt(request, data: ReceiptSchemaIn):
    with transaction.atomic():
        item_payloads = [_build_receipt_item_payload(item_data) for item_data in data.items]
        validate_receipt_writeoff_items(item_payloads)

        header = data.dict(exclude={'items'})
        _validate_settlement_partners(header, item_payloads, is_receipt=True, user=request.auth)
        header = _inherit_settlement_dimensions(header, item_payloads, is_receipt=True)
        receipt = Receipt(**apply_owner_defaults(header, request.auth))
        receipt.sys_creator = request.auth
        receipt.save()

        total_amount = Decimal('0')
        for payload in item_payloads:
            item = ReceiptItem(receipt=receipt, **payload)
            item.save()
            total_amount += item.amount

        receipt.total_amount = total_amount
        receipt.save(update_fields=['total_amount', 'sys_update_datetime'])

    return receipt


@router.delete("/receipt/{receipt_id}", response=ReceiptSchemaOut, summary="删除收款单")
def delete_receipt(request, receipt_id: str):
    receipt = get_object_or_404(Receipt, id=receipt_id)
    assert_object_in_scope(receipt, request.auth, "receipt")
    if receipt.status not in ['draft', 'cancelled']:
        raise_business_error(ErrorCode.ERP_DELETE_STATUS_FORBIDDEN, "只能删除草稿或已取消状态的收款单")
    return delete(receipt_id, Receipt)


@router.put("/receipt/{receipt_id}", response=ReceiptDetailSchema, summary="更新收款单")
def update_receipt(request, receipt_id: str, data: ReceiptSchemaIn):
    with transaction.atomic():
        receipt = get_object_or_404(Receipt.objects.select_for_update(), id=receipt_id)
        assert_object_in_scope(receipt, request.auth, "receipt")
        if receipt.status not in ['draft', 'pending']:
            raise_business_error(ErrorCode.ERP_UPDATE_STATUS_FORBIDDEN, "只能修改草稿或待审核状态的收款单")

        item_payloads = [_build_receipt_item_payload(item_data) for item_data in data.items]
        validate_receipt_writeoff_items(item_payloads, exclude_receipt_id=str(receipt.id))

        header = _inherit_settlement_dimensions(data.dict(exclude={'items'}), item_payloads, is_receipt=True)
        _validate_settlement_partners(header, item_payloads, is_receipt=True, user=request.auth)
        for field, value in header.items():
            setattr(receipt, field, value)
        receipt.sys_modifier = request.auth
        receipt.save()

        receipt.items.all().delete()
        total_amount = Decimal('0')
        for payload in item_payloads:
            item = ReceiptItem(receipt=receipt, **payload)
            item.save()
            total_amount += item.amount

        receipt.total_amount = total_amount
        receipt.save(update_fields=['number', 'client_id', 'account_id', 'charge_item_id', 'receipt_date', 'remark', 'total_amount', 'sys_modifier', 'sys_update_datetime'])

    return receipt


@router.get("/receipt", response=List[ReceiptSchemaOut], summary="获取收款单列表")
@paginate(MyPagination)
def list_receipt(request, filters: ReceiptFilters = Query(...)):
    qs = apply_data_scope(retrieve(request, Receipt, filters), request.auth, "receipt")
    return qs.select_related('client', 'account', 'charge_item', 'dept')


@router.get("/receipt/{receipt_id}", response=ReceiptDetailSchema, summary="获取收款单详情")
def get_receipt(request, receipt_id: str):
    receipt = get_object_or_404(
        Receipt.objects.select_related('client', 'account', 'charge_item', 'dept').prefetch_related('items__sales_order', 'items__sales_out'),
        id=receipt_id
    )
    assert_object_in_scope(receipt, request.auth, "receipt")
    return receipt


@router.put("/receipt/{receipt_id}/status", summary="更新收款单状态")
def update_receipt_status(request, receipt_id: str, data: StatusUpdateSchema):
    valid_statuses = [s[0] for s in Receipt.STATUS_CHOICES]
    if data.status not in valid_statuses:
        raise_business_error(
            ErrorCode.ERP_INVALID_STATUS,
            f"无效的状态，可选值: {', '.join(valid_statuses)}",
            data={"valid_statuses": valid_statuses},
        )

    with transaction.atomic():
        receipt = get_object_or_404(Receipt.objects.select_for_update(), id=receipt_id)
        assert_object_in_scope(receipt, request.auth, "receipt")
        old_status = receipt.status
        validate_status_transition(old_status, data.status, APPROVAL_TRANSITIONS, '收款单')
        if old_status != 'approved' and data.status == 'approved':
            validate_receipt_reservations(receipt)
        assert_doc_project_required(receipt, doc_label='收款单', new_status=data.status)
        receipt.status = data.status
        receipt.sys_modifier = request.auth
        _sync_receipt_status_side_effects(receipt, old_status, data.status, request=request)

    return response_success(f"收款单状态已更新为: {dict(Receipt.STATUS_CHOICES).get(receipt.status)}")


# ==================== 收支记录 API ====================

@router.post("/charge", response=ChargeSchemaOut, summary="创建收支记录")
def create_charge(request, data: ChargeSchemaIn):
    charge = Charge(**data.dict())
    charge.sys_creator = request.auth
    charge.save()
    return charge


@router.delete("/charge/{charge_id}", response=ChargeSchemaOut, summary="删除收支记录")
def delete_charge(request, charge_id: str):
    charge = get_object_or_404(Charge, id=charge_id)
    if charge.status not in ['draft', 'cancelled']:
        raise_business_error(ErrorCode.ERP_DELETE_STATUS_FORBIDDEN, "只能删除草稿或已取消状态的收支记录")
    return delete(charge_id, Charge)


@router.put("/charge/{charge_id}", response=ChargeSchemaOut, summary="更新收支记录")
def update_charge(request, charge_id: str, data: ChargeSchemaIn):
    charge = get_object_or_404(Charge, id=charge_id)
    if charge.status not in ['draft', 'pending']:
        raise_business_error(ErrorCode.ERP_UPDATE_STATUS_FORBIDDEN, "只能修改草稿或待审核状态的收支记录")

    for field, value in data.dict().items():
        setattr(charge, field, value)
    charge.sys_modifier = request.auth
    charge.save()
    return charge


@router.get("/charge", response=List[ChargeSchemaOut], summary="获取收支记录列表")
@paginate(MyPagination)
def list_charge(request, filters: ChargeFilters = Query(...)):
    return retrieve(request, Charge, filters).select_related('account', 'charge_item', 'dept')


@router.get("/charge/{charge_id}", response=ChargeSchemaOut, summary="获取收支记录详情")
def get_charge(request, charge_id: str):
    return get_object_or_404(
        Charge.objects.select_related('account', 'charge_item', 'dept'), id=charge_id
    )


@router.put("/charge/{charge_id}/status", summary="更新收支记录状态")
def update_charge_status(request, charge_id: str, data: StatusUpdateSchema):
    valid_statuses = [s[0] for s in Charge.STATUS_CHOICES]
    if data.status not in valid_statuses:
        raise_business_error(
            ErrorCode.ERP_INVALID_STATUS,
            f"无效的状态，可选值: {', '.join(valid_statuses)}",
            data={"valid_statuses": valid_statuses},
        )

    with transaction.atomic():
        charge = get_object_or_404(Charge, id=charge_id)
        old_status = charge.status
        validate_status_transition(old_status, data.status, APPROVAL_TRANSITIONS, '收支记录')
        assert_doc_project_required(charge, doc_label='其他收支', new_status=data.status)
        budget_warn = None
        # 仅支出类控预算（销售单据不挂支出占用）
        if getattr(charge, 'type', '') == 'expenditure':
            budget_warn = check_budget_allows(
                accounting_project_id=charge.project_id,
                doc_label='其他收支',
                new_status=data.status,
                old_status=old_status,
                occupy_kind='charge',
                doc=charge,
            )
        charge.status = data.status
        charge.sys_modifier = request.auth
        _sync_charge_status_side_effects(charge, old_status, data.status)

    msg = f"收支记录状态已更新为: {dict(Charge.STATUS_CHOICES).get(charge.status)}"
    if budget_warn:
        msg = f"{msg}；{budget_warn}"
    return response_success(msg)


# ==================== 账户转账 API ====================

@router.post("/account-transfer", response=AccountTransferSchemaOut, summary="创建账户转账")
def create_account_transfer(request, data: AccountTransferSchemaIn):
    if data.out_account_id == data.in_account_id:
        raise_business_error(ErrorCode.ERP_ACCOUNT_CONFLICT, "转出账户和转入账户不能相同")

    with transaction.atomic():
        account_transfer = AccountTransfer(**data.dict())
        account_transfer.sys_creator = request.auth
        account_transfer.save()

        from core.erp.status_service import _update_account_balance

        _update_account_balance(data.out_account_id, -(data.transfer_amount + data.service_charge))
        _update_account_balance(data.in_account_id, data.transfer_amount)

        # 重新加载关联账户，便于按账户类型选现金/银行科目
        account_transfer = AccountTransfer.objects.select_related(
            'out_account', 'in_account'
        ).get(id=account_transfer.id)
        from core.erp.ledger_service import sync_account_transfer_voucher
        sync_account_transfer_voucher(account_transfer, create=True)

    return account_transfer


@router.get("/account-transfer", response=List[AccountTransferSchemaOut], summary="获取账户转账列表")
@paginate(MyPagination)
def list_account_transfer(request, filters: AccountTransferFilters = Query(...)):
    return retrieve(request, AccountTransfer, filters).select_related('out_account', 'in_account')


@router.get("/account-transfer/{transfer_id}", response=AccountTransferSchemaOut, summary="获取账户转账详情")
def get_account_transfer(request, transfer_id: str):
    return get_object_or_404(AccountTransfer.objects.select_related('out_account', 'in_account'), id=transfer_id)


@router.delete("/account-transfer/{transfer_id}", response=AccountTransferSchemaOut, summary="删除账户转账")
def delete_account_transfer(request, transfer_id: str):
    with transaction.atomic():
        transfer = get_object_or_404(
            AccountTransfer.objects.select_related('out_account', 'in_account'),
            id=transfer_id,
        )
        from core.erp.status_service import _update_account_balance
        from core.erp.ledger_service import sync_account_transfer_voucher

        sync_account_transfer_voucher(transfer, create=False)
        _update_account_balance(transfer.out_account_id, transfer.transfer_amount + transfer.service_charge)
        _update_account_balance(transfer.in_account_id, -transfer.transfer_amount)
        return delete(transfer_id, AccountTransfer)


# ==================== 应收应付 API ====================

@router.get("/finance/client-receivable", response=List[ReceivablePayableSchema], summary="获取客户应收账款")
def get_client_receivable(request, client_id: str = Query(None)):
    """贸易一体：出库未收 + 期初未核 − 预收。"""
    from core.erp.arap_service import partner_summaries

    return partner_summaries(direction='receivable', partner_id=client_id or None, user=request.auth)


@router.get("/finance/supplier-payable", response=List[ReceivablePayableSchema], summary="获取供应商应付账款")
def get_supplier_payable(request, supplier_id: str = Query(None)):
    """贸易一体：入库未付 + 期初未核 − 预付。"""
    from core.erp.arap_service import partner_summaries

    return partner_summaries(direction='payable', partner_id=supplier_id or None, user=request.auth)


@router.get("/finance/open-items", summary="往来未结明细")
def get_open_items(
    request,
    direction: str = Query(...),
    client_id: str = Query(None),
    supplier_id: str = Query(None),
    include_advance: bool = Query(True),
):
    from core.erp.arap_service import list_open_items

    return list_open_items(
        direction=direction,
        client_id=client_id,
        supplier_id=supplier_id,
        include_advance=include_advance,
        user=request.auth,
    )
