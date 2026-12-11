# -*- coding: utf-8 -*-
"""POS 支付网关服务：沙箱模拟 + DB 持久化 + 真实通道适配"""
from __future__ import annotations

import time
import uuid
from typing import Optional

from django.db import transaction
from django.utils import timezone

from common.business_exceptions import raise_business_error
from common.error_codes import ErrorCode
from core.erp.money_utils import to_money
from core.pos.payment_channel import detect_channel_from_auth_code, get_channel, payment_sandbox_enabled
from core.pos.payment_model import PosGatewayPayment, PosGatewayRefund
from core.pos.pos_model import PosOrder


def _sandbox_enabled() -> bool:
    return payment_sandbox_enabled()


def _next_payment_no() -> str:
    return f"PAY{int(time.time() * 1000)}{uuid.uuid4().hex[:4].upper()}"


def _next_refund_no() -> str:
    return f"REF{int(time.time() * 1000)}{uuid.uuid4().hex[:4].upper()}"


def _build_channel_payload(channel: str, payment_no: str, amount, subject: str = '') -> dict:
    client = get_channel(channel)
    result = client.create(
        payment_no=payment_no,
        amount=amount,
        subject=subject or f'订单 {payment_no}',
    )
    return {
        'status': result.get('status') or 'pending',
        'pay_url': result.get('pay_url'),
        'qr_code': result.get('qr_code'),
        'pay_params': result.get('pay_params') or {},
        'transaction_id': result.get('transaction_id'),
        'raw': result.get('raw') or {},
    }


def _build_barcode_payload(channel: str, payment_no: str, amount, subject: str, auth_code: str) -> dict:
    client = get_channel(channel)
    result = client.pay_barcode(
        payment_no=payment_no,
        amount=amount,
        subject=subject or f'订单 {payment_no}',
        auth_code=auth_code,
    )
    return {
        'status': result.get('status') or 'processing',
        'pay_url': result.get('pay_url'),
        'qr_code': result.get('qr_code'),
        'pay_params': result.get('pay_params') or {},
        'transaction_id': result.get('transaction_id'),
        'raw': result.get('raw') or {},
    }


def list_channels() -> list[dict]:
    sandbox = _sandbox_enabled()
    return [
        {'channel': 'wechat_pay', 'name': '微信支付', 'icon': 'wechat-pay', 'enabled': True, 'sandbox': sandbox},
        {'channel': 'alipay', 'name': '支付宝', 'icon': 'alipay', 'enabled': True, 'sandbox': sandbox},
        {'channel': 'union_pay', 'name': '银联支付', 'icon': 'union-pay', 'enabled': True, 'sandbox': sandbox},
        {'channel': 'cash', 'name': '现金支付', 'icon': 'cash', 'enabled': True, 'sandbox': False},
        {'channel': 'balance', 'name': '余额支付', 'icon': 'balance', 'enabled': True, 'sandbox': False},
    ]


def serialize_payment(payment: PosGatewayPayment) -> dict:
    return {
        'payment_id': str(payment.id),
        'payment_no': payment.payment_no,
        'order_id': payment.order_id,
        'order_no': payment.order_no,
        'amount': float(payment.amount),
        'refunded_amount': float(payment.refunded_amount or 0),
        'channel': payment.channel,
        'status': payment.status,
        'pay_url': payment.pay_url,
        'qr_code': payment.qr_code,
        'pay_params': payment.pay_params or {},
        'transaction_id': payment.transaction_id,
        'created_at': payment.sys_create_datetime.isoformat() if payment.sys_create_datetime else None,
        'paid_at': payment.paid_at.isoformat() if payment.paid_at else None,
        'cancelled_at': payment.cancelled_at.isoformat() if payment.cancelled_at else None,
        'sandbox': payment.sandbox,
        'extra': payment.extra or {},
    }


@transaction.atomic
def create_gateway_payment(
    *,
    order_id: str,
    order_no: str,
    amount,
    channel: str,
    subject: str = '',
    client_ip: str = '',
    extra: Optional[dict] = None,
    creator=None,
    mark_success: bool = False,
    transaction_id: str = '',
) -> PosGatewayPayment:
    amount = to_money(amount)
    if amount <= 0:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '支付金额必须大于 0')
    if channel not in dict(PosGatewayPayment.CHANNEL_CHOICES):
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, f'不支持的支付渠道: {channel}')

    pos_order = PosOrder.objects.filter(id=order_id).first()
    payment_no = _next_payment_no()
    payload = _build_channel_payload(channel, payment_no, amount, subject=subject)
    status = 'success' if mark_success else payload['status']

    payment = PosGatewayPayment(
        payment_no=payment_no,
        order_id=str(order_id),
        order_no=order_no or (pos_order.number if pos_order else ''),
        pos_order=pos_order,
        amount=amount,
        channel=channel,
        status=status,
        subject=subject or f'订单 {order_no}',
        pay_url=None if mark_success else payload.get('pay_url'),
        qr_code=None if mark_success else payload.get('qr_code'),
        pay_params={} if mark_success else (payload.get('pay_params') or {}),
        extra={**(extra or {}), 'channel_raw': payload.get('raw') or {}},
        client_ip=client_ip or None,
        sandbox=_sandbox_enabled() or channel in ('cash', 'balance'),
    )
    if status == 'success':
        payment.paid_at = timezone.now()
        payment.transaction_id = (
            transaction_id or payload.get('transaction_id') or f'TXN{int(time.time() * 1000)}'
        )
    if creator is not None:
        payment.sys_creator = creator
    payment.save()
    return payment


@transaction.atomic
def create_barcode_payment(
    *,
    amount,
    auth_code: str,
    order_id: str = '',
    order_no: str = '',
    subject: str = '',
    client_ip: str = '',
    extra: Optional[dict] = None,
    creator=None,
) -> PosGatewayPayment:
    """收银扫顾客付款码（被扫）。渠道由付款码前缀自动识别。"""
    amount = to_money(amount)
    if amount <= 0:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '支付金额必须大于 0')
    code = str(auth_code or '').strip()
    try:
        channel = detect_channel_from_auth_code(code)
    except ValueError as exc:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, str(exc))

    pos_order = PosOrder.objects.filter(id=order_id).first() if order_id else None
    payment_no = _next_payment_no()
    try:
        payload = _build_barcode_payload(channel, payment_no, amount, subject, code)
    except Exception as exc:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, f'付款码支付失败: {exc}')

    status = payload.get('status') or 'processing'
    if status not in ('success', 'processing', 'pending', 'failed'):
        status = 'processing'

    payment = PosGatewayPayment(
        payment_no=payment_no,
        order_id=str(order_id or f'POS-TMP-{payment_no}'),
        order_no=order_no or (pos_order.number if pos_order else payment_no),
        pos_order=pos_order,
        amount=amount,
        channel=channel,
        status=status,
        subject=subject or f'收银付款 {payment_no}',
        pay_url=None,
        qr_code=None,
        pay_params=payload.get('pay_params') or {},
        extra={
            **(extra or {}),
            'pay_mode': 'barcode',
            'channel_raw': payload.get('raw') or {},
            'pos_pay_type': 'wechat' if channel == 'wechat_pay' else 'alipay',
        },
        client_ip=client_ip or None,
        sandbox=_sandbox_enabled() or payment_sandbox_enabled(channel),
    )
    if status == 'success':
        payment.paid_at = timezone.now()
        payment.transaction_id = payload.get('transaction_id') or f'TXN{int(time.time() * 1000)}'
    elif payload.get('transaction_id'):
        payment.transaction_id = payload.get('transaction_id')
    if creator is not None:
        payment.sys_creator = creator
    payment.save()
    return payment


@transaction.atomic
def query_and_settle_payment(
    *,
    payment_id: str = '',
    payment_no: str = '',
    order_id: str = '',
    force_success: bool = True,
) -> PosGatewayPayment:
    qs = PosGatewayPayment.objects.all()
    payment = None
    if payment_id:
        payment = qs.filter(id=payment_id).first()
    elif payment_no:
        payment = qs.filter(payment_no=payment_no).first()
    elif order_id:
        payment = qs.filter(order_id=order_id).order_by('-sys_create_datetime').first()

    if not payment:
        raise_business_error(ErrorCode.COMMON_NOT_FOUND, '支付单不存在', status_code=404)

    # 正式通道 / 付款码：向微信/支付宝查单；沙箱仅在 force_success 时自动成功
    if payment.status in ('pending', 'processing'):
        if payment.sandbox and force_success and (payment.extra or {}).get('pay_mode') != 'barcode':
            payment.status = 'success'
            payment.paid_at = timezone.now()
            payment.transaction_id = payment.transaction_id or f'TXN{int(time.time() * 1000)}'
            payment.save(update_fields=['status', 'paid_at', 'transaction_id', 'sys_update_datetime'])
        elif payment.sandbox and (payment.extra or {}).get('pay_mode') == 'barcode' and force_success:
            # 付款码沙箱已在 create 时成功；若仍 processing 则再查一次模拟成功
            payment.status = 'success'
            payment.paid_at = timezone.now()
            payment.transaction_id = payment.transaction_id or f'TXN{int(time.time() * 1000)}'
            payment.save(update_fields=['status', 'paid_at', 'transaction_id', 'sys_update_datetime'])
        elif not payment.sandbox:
            try:
                channel = get_channel(payment.channel)
                result = channel.query(
                    payment_no=payment.payment_no,
                    transaction_id=payment.transaction_id or '',
                )
                if result.get('status') == 'success':
                    payment.status = 'success'
                    payment.paid_at = timezone.now()
                    payment.transaction_id = result.get('transaction_id') or payment.transaction_id
                    payment.save(update_fields=['status', 'paid_at', 'transaction_id', 'sys_update_datetime'])
                elif result.get('status') == 'processing':
                    payment.status = 'processing'
                    payment.save(update_fields=['status', 'sys_update_datetime'])
                elif result.get('status') in ('failed', 'cancelled'):
                    payment.status = result['status']
                    payment.save(update_fields=['status', 'sys_update_datetime'])
            except Exception:
                pass
    if payment.status == 'success':
        _try_fulfill_pos_order(payment)
    return payment


@transaction.atomic
def cancel_gateway_payment(payment_id: str) -> PosGatewayPayment:
    payment = PosGatewayPayment.objects.filter(id=payment_id).first()
    if not payment:
        raise_business_error(ErrorCode.COMMON_NOT_FOUND, '支付单不存在', status_code=404)
    if payment.status != 'pending':
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '当前状态不允许取消')
    payment.status = 'cancelled'
    payment.cancelled_at = timezone.now()
    payment.save(update_fields=['status', 'cancelled_at', 'sys_update_datetime'])
    return payment


@transaction.atomic
def refund_gateway_payment(
    *,
    payment_id: str,
    refund_amount,
    reason: str = '',
) -> PosGatewayRefund:
    payment = PosGatewayPayment.objects.select_for_update().filter(id=payment_id).first()
    if not payment:
        raise_business_error(ErrorCode.COMMON_NOT_FOUND, '支付单不存在', status_code=404)
    if payment.status not in ('success', 'refunded'):
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '当前状态不允许退款')

    amount = to_money(refund_amount)
    already = to_money(payment.refunded_amount or 0)
    if amount <= 0:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '退款金额必须大于 0')
    if already + amount > to_money(payment.amount):
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '退款金额不能大于可退余额')

    refund = PosGatewayRefund.objects.create(
        refund_no=_next_refund_no(),
        payment=payment,
        refund_amount=amount,
        status='success',
        reason=reason or None,
        refunded_at=timezone.now(),
    )
    payment.refunded_amount = already + amount
    if payment.refunded_amount >= to_money(payment.amount):
        payment.status = 'refunded'
    payment.save(update_fields=['refunded_amount', 'status', 'sys_update_datetime'])
    return refund


def mark_payment_success_by_notify(payment_no: str, transaction_id: str = '') -> Optional[PosGatewayPayment]:
    payment = PosGatewayPayment.objects.filter(payment_no=payment_no).first()
    if not payment:
        return None
    if payment.status in ('success', 'refunded'):
        return payment
    payment.status = 'success'
    payment.paid_at = timezone.now()
    payment.transaction_id = transaction_id or payment.transaction_id or f'TXN{int(time.time() * 1000)}'
    payment.save(update_fields=['status', 'paid_at', 'transaction_id', 'sys_update_datetime'])
    _try_fulfill_pos_order(payment)
    return payment


def _try_fulfill_pos_order(payment: PosGatewayPayment) -> None:
    """When gateway payment succeeds, sync POS payment line and fulfill if fully paid."""
    if payment.status != 'success' or not payment.pos_order_id:
        return
    from core.pos.pos_service import PosOrderService

    order = payment.pos_order
    if not order:
        return
    extra = payment.extra or {}
    pos_payment_id = extra.get('pos_payment_id')
    if pos_payment_id:
        from core.pos.pos_model import PosPayment

        PosPayment.objects.filter(id=pos_payment_id, payment_status='pending').update(
            payment_status='success',
            transaction_id=payment.transaction_id or '',
            payment_time=timezone.now(),
        )
    else:
        # Create a success payment line if gateway was created independently.
        existing = order.payments.filter(
            is_deleted=False,
            payment_amount=payment.amount,
            payment_status__in=('success', 'completed', 'pending'),
        ).first()
        if not existing:
            PosOrderService._add_payment_line(
                order,
                {
                    'wechat_pay': 'wechat',
                    'alipay': 'alipay',
                    'union_pay': 'card',
                    'cash': 'cash',
                    'balance': 'member_balance',
                }.get(payment.channel, 'cash'),
                payment.amount,
                transaction_id=payment.transaction_id or '',
                status='success',
            )
    PosOrderService._fulfill_paid_order(order)
