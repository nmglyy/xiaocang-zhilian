# -*- coding: utf-8 -*-
"""POS 支付网关 API（沙箱可联调，记录落库）"""
import json
from typing import Optional

from ninja import Router, Schema

from common.fu_auth import BearerAuth
from common.fu_schema import response_success
from core.pos.payment_service import (
    cancel_gateway_payment,
    create_barcode_payment,
    create_gateway_payment,
    list_channels,
    mark_payment_success_by_notify,
    query_and_settle_payment,
    refund_gateway_payment,
    serialize_payment,
)
from core.pos.payment_model import PosGatewayPayment

router = Router(auth=BearerAuth())


class PaymentCreateSchema(Schema):
    order_id: str
    order_no: str
    amount: float
    channel: str
    subject: Optional[str] = None
    body: Optional[str] = None
    client_ip: Optional[str] = None
    return_url: Optional[str] = None
    notify_url: Optional[str] = None
    extra: Optional[dict] = None


class BarcodePaySchema(Schema):
    """收银扫顾客付款码（微信/支付宝被扫）。"""
    amount: float
    auth_code: str
    order_id: Optional[str] = None
    order_no: Optional[str] = None
    subject: Optional[str] = None
    client_ip: Optional[str] = None
    extra: Optional[dict] = None


class RefundSchema(Schema):
    payment_id: str
    refund_amount: float
    reason: Optional[str] = None
    refund_no: Optional[str] = None


class ResponseSchema(Schema):
    code: int
    msg: str
    data: Optional[dict | list] = None


def success_response(data, msg: str = '操作成功'):
    return {'code': 200, 'msg': msg, 'data': data}


@router.get('/channels', response=ResponseSchema, summary='获取支付渠道')
def get_payment_channels(request):
    return success_response(list_channels())


@router.post('/create', response=ResponseSchema, summary='创建支付单')
def create_payment(request, data: PaymentCreateSchema):
    payment = create_gateway_payment(
        order_id=data.order_id,
        order_no=data.order_no,
        amount=data.amount,
        channel=data.channel,
        subject=data.subject or data.body or '',
        client_ip=data.client_ip or '',
        extra=data.extra,
        creator=getattr(request, 'auth', None),
    )
    return success_response(serialize_payment(payment), '创建成功')


@router.post('/barcode', response=ResponseSchema, summary='付款码支付（收银扫顾客码）')
def barcode_payment(request, data: BarcodePaySchema):
    payment = create_barcode_payment(
        amount=data.amount,
        auth_code=data.auth_code,
        order_id=data.order_id or '',
        order_no=data.order_no or '',
        subject=data.subject or '',
        client_ip=data.client_ip or '',
        extra=data.extra,
        creator=getattr(request, 'auth', None),
    )
    result = serialize_payment(payment)
    result['pos_pay_type'] = (payment.extra or {}).get('pos_pay_type') or (
        'wechat' if payment.channel == 'wechat_pay' else 'alipay'
    )
    return success_response(result, '支付已受理')


@router.get('/query', response=ResponseSchema, summary='查询支付结果')
def query_payment(
    request,
    payment_id: Optional[str] = None,
    payment_no: Optional[str] = None,
    order_id: Optional[str] = None,
):
    payment = query_and_settle_payment(
        payment_id=payment_id or '',
        payment_no=payment_no or '',
        order_id=order_id or '',
    )
    result = serialize_payment(payment)
    result['receipt_url'] = f'https://api.example.com/receipt/{payment.payment_no}' if payment.status == 'success' else None
    return success_response(result)


@router.post('/cancel', response=ResponseSchema, summary='取消支付单')
def cancel_payment(request, payment_id: str):
    payment = cancel_gateway_payment(payment_id)
    return success_response({'payment_id': str(payment.id), 'status': payment.status}, '取消成功')


@router.post('/refund', response=ResponseSchema, summary='发起退款')
def refund_payment(request, data: RefundSchema):
    refund = refund_gateway_payment(
        payment_id=data.payment_id,
        refund_amount=data.refund_amount,
        reason=data.reason or '',
    )
    return success_response(
        {
            'refund_id': str(refund.id),
            'refund_no': refund.refund_no,
            'payment_id': data.payment_id,
            'refund_amount': float(refund.refund_amount),
            'status': refund.status,
            'refunded_at': refund.refunded_at.isoformat() if refund.refunded_at else None,
        },
        '退款成功',
    )


@router.get('/records', response=ResponseSchema, summary='获取支付记录')
def get_payment_records(
    request,
    order_id: Optional[str] = None,
    channel: Optional[str] = None,
    limit: int = 20,
):
    qs = PosGatewayPayment.objects.all()
    if order_id:
        qs = qs.filter(order_id=order_id)
    if channel:
        qs = qs.filter(channel=channel)
    rows = [serialize_payment(item) for item in qs.order_by('-sys_create_datetime')[: max(1, min(limit, 100))]]
    return success_response(rows)


@router.post('/notify/{channel}', response=ResponseSchema, summary='支付回调通知', auth=None)
def payment_notify(request, channel: str):
    body = json.loads(request.body) if request.body else {}
    payment_no = body.get('out_trade_no') or body.get('order_no') or body.get('payment_no')
    if payment_no:
        mark_payment_success_by_notify(
            payment_no,
            transaction_id=body.get('transaction_id') or body.get('trade_no') or '',
        )
    return success_response({'channel': channel, 'received': True})


@router.post('/sandbox/confirm/{payment_id}', response=ResponseSchema, summary='沙箱确认支付成功')
def sandbox_confirm(request, payment_id: str):
    payment = query_and_settle_payment(payment_id=payment_id, force_success=True)
    return success_response(serialize_payment(payment), '沙箱支付已确认')
