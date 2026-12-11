#!/usr/bin/env python
# -*- coding: utf-8 -*-

from ninja import Router
from ninja.errors import HttpError

from .api_common import POS_PAYMENT_METHODS, current_user_id, request_json, success
from .pos_schema import (
    PosCouponListResponseSchema,
    PosOptionalEmptyResponseSchema,
    PosOrderListResponseSchema,
    PosOrderResponseSchema,
    PosOrderStatusResponseSchema,
    PosOrderSummaryPageResponseSchema,
    PosOrderSummaryResponseSchema,
    PosPaymentMethodListResponseSchema,
    PosRefundListResponseSchema,
    PosRefundResponseSchema,
    PosVerifyCartInfoResponseSchema,
)
from .pos_service import PosOrderService

router = Router()


@router.post('/order/create/{uid}', response=PosOrderResponseSchema, summary='Create POS order')
def create_order(request, uid: str, data: dict | None = None):
    payload = request_json(request, data)
    # Walk-in / bad path segments (e.g. JS `undefined`) must not become client_id
    if str(uid) not in {'', '0', 'undefined', 'null', 'None'}:
        payload['client_id'] = payload.get('client_id') or uid
    try:
        order = PosOrderService.create_order(current_user_id(request), payload, hang=False)
    except ValueError as exc:
        raise HttpError(400, str(exc))
    return success(PosOrderService.get_order_info(str(order.id)), 'order created')


@router.post('/order/get_order_list', response=PosOrderListResponseSchema, summary='POS order list')
def get_order_list(request, data: dict | None = None):
    current_user_id(request)
    return success(PosOrderService.list_orders(request_json(request, data)))


@router.get('/order/get_order_Info/{order_id}', response=PosOrderResponseSchema, summary='POS order detail')
def get_order_info(request, order_id: str):
    current_user_id(request)
    return success(PosOrderService.get_order_info(order_id))


@router.get('/order/get_order_status/{order_id}', response=PosOrderStatusResponseSchema, summary='POS order status')
def get_order_status(request, order_id: str):
    current_user_id(request)
    return success(PosOrderService.get_order_status(order_id))


@router.post('/order/pay/{order_id}', response=PosOrderResponseSchema, summary='POS order payment')
def order_pay(request, order_id: str, data: dict | None = None):
    current_user_id(request)
    try:
        return success(PosOrderService.pay_order(order_id, request_json(request, data)), 'payment success')
    except ValueError as exc:
        raise HttpError(400, str(exc))


@router.post('/order/cancel/{order_id}', response=PosOrderResponseSchema, summary='Cancel unpaid POS order')
def order_cancel(request, order_id: str, data: dict | None = None):
    current_user_id(request)
    payload = request_json(request, data)
    try:
        return success(
            PosOrderService.cancel_order(order_id, reason=payload.get('reason') or ''),
            'order cancelled',
        )
    except ValueError as exc:
        raise HttpError(400, str(exc))


@router.get('/order/{order_id}/receipt', response=dict, summary='POS order receipt JSON')
def get_order_receipt(request, order_id: str):
    current_user_id(request)
    order = PosOrderService._resolve_order(order_id)
    return success(PosOrderService.build_receipt_payload(order))


@router.post('/order/{order_id}/print-receipt', response=dict, summary='Build and mock-print POS receipt')
def print_order_receipt(request, order_id: str):
    current_user_id(request)
    from datetime import datetime

    from core.pos.print_api import MockPrinter, PrintStatus, PrintType, generate_task_id, _print_tasks

    order = PosOrderService._resolve_order(order_id)
    payload = PosOrderService.build_receipt_payload(order)
    content = {
        'order_no': payload['order_no'],
        'store_name': payload['store_name'],
        'store_address': payload.get('store_address') or None,
        'store_phone': payload.get('store_phone') or None,
        'cashier_name': payload.get('cashier_name') or '',
        'print_time': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        'items': [
            {
                'name': item['name'],
                'quantity': item['quantity'],
                'unit_price': item['unit_price'],
                'total_price': item['total_price'],
                'specification': item.get('spec') or None,
            }
            for item in payload.get('items') or []
        ],
        'subtotal': payload.get('subtotal') or 0,
        'discount': payload.get('discount') or 0,
        'tax': payload.get('tax') or 0,
        'total_amount': payload.get('payable_amount') or 0,
        'payment_method': payload.get('payment_method') or 'unpaid',
        'paid_amount': payload.get('paid_amount') or 0,
        'change': payload.get('change') or 0,
        'member_name': payload.get('member_name'),
        'member_points': payload.get('points_earned'),
        'barcode': payload.get('barcode'),
        'footer_message': payload.get('footer_message'),
    }
    result = MockPrinter.print_receipt(content)
    task_id = generate_task_id()
    task = {
        'id': task_id,
        'print_type': PrintType.RECEIPT.value,
        'printer_name': 'default',
        'status': PrintStatus.SUCCESS.value if result['success'] else PrintStatus.FAILED.value,
        'content': content,
        'created_at': datetime.now().isoformat(),
        'printed_at': datetime.now().isoformat() if result['success'] else None,
        'error_message': None if result['success'] else '打印失败',
    }
    _print_tasks[task_id] = task
    return success(
        {
            'task_id': task_id,
            'status': task['status'],
            'receipt': payload,
            'receipt_text': result.get('content'),
        },
        '打印成功',
    )


@router.post('/order/cashier/hang', response=PosOrderSummaryResponseSchema, summary='Create hang order')
def create_hang_order(request, data: dict | None = None):
    payload = request_json(request, data)
    try:
        order = PosOrderService.create_order(current_user_id(request), payload, hang=True)
    except ValueError as exc:
        raise HttpError(400, str(exc))
    return success(PosOrderService._serialize_order_summary(order), '挂单成功')


@router.post('/order/cashier/hang/pickup', response=PosOrderSummaryResponseSchema, summary='Pickup hang order')
def pickup_hang_order(request, data: dict | None = None):
    payload = request_json(request, data)
    hang_id = payload.get('id') or payload.get('order_id')
    if not hang_id:
        raise HttpError(400, 'missing hang order id')
    try:
        result = PosOrderService.pickup_hang_order(current_user_id(request), str(hang_id))
    except ValueError as exc:
        raise HttpError(400, str(exc))
    return success(result, '取单成功')


@router.get('/order/get_hang_list/{cashier_id}', response=dict, summary='Hang order list')
def get_hang_order_list(request, cashier_id: str, keyword: str = '', page: int = 1, limit: int = 12):
    current_user_id(request)
    return success(PosOrderService.list_hang_orders(cashier_id, keyword=keyword, page=page, limit=limit))


@router.get('/order/get_user_list/{order_id}', response=dict, summary='Hang order detail')
def get_hang_order_detail(request, order_id: str):
    current_user_id(request)
    return success(PosOrderService.get_hang_order(order_id))


@router.delete('/order/del_hang', response=PosOptionalEmptyResponseSchema, summary='Delete hang order')
@router.delete('/order/cashier/hang', response=PosOptionalEmptyResponseSchema, summary='Delete hang order alias')
def delete_hang_order(request, id: str = None):
    current_user_id(request)
    if not id:
        return {'code': 400, 'msg': 'missing hang order id', 'data': None}
    PosOrderService.delete_hang_order(id)
    return success({}, 'deleted')


@router.post('/order/refund/{order_id}', response=PosRefundResponseSchema, summary='POS order refund')
def refund_order(request, order_id: str, data: dict | None = None):
    try:
        payload = PosOrderService.refund_order(order_id, request_json(request, data), current_user_id(request))
    except ValueError as exc:
        raise HttpError(400, str(exc))
    return success(payload, 'refund completed')


@router.put('/order/refund/remark/{refund_id}', response=PosRefundResponseSchema, summary='Update refund remark')
def update_refund_remark(request, refund_id: str, data: dict | None = None):
    current_user_id(request)
    payload = request_json(request, data)
    return success(PosOrderService.update_refund_remark(refund_id, payload.get('remark', '')), 'saved')


@router.get('/order/get_refund_list', response=PosRefundListResponseSchema, summary='POS refund list')
def get_refund_list(request, keyword: str = '', page: int = 1, limit: int = 10, time: str = '', refund_type: str = ''):
    current_user_id(request)
    return success(PosOrderService.list_refunds({'keyword': keyword, 'page': page, 'limit': limit, 'time': time, 'refund_type': refund_type}))


@router.get('/order/get_refund_Info/{refund_id}', response=PosRefundResponseSchema, summary='POS refund detail')
def get_refund_info(request, refund_id: str):
    current_user_id(request)
    return success(PosOrderService.get_refund_info(refund_id))


@router.post('/order/get_verify_list', response=PosOrderSummaryPageResponseSchema, summary='POS verify list')
def get_verify_list(request, data: dict | None = None):
    current_user_id(request)
    return success(PosOrderService.list_verify_orders(request_json(request, data)))


@router.get('/order/verify_cart_info', response=PosVerifyCartInfoResponseSchema, summary='POS verify cart info')
def get_verify_cart_info(request, id: str = None):
    current_user_id(request)
    return success(PosOrderService.verify_cart_info(None, {'id': id}))


@router.get('/order/verify_cart_info/{order_id}', response=PosVerifyCartInfoResponseSchema, summary='POS verify cart info by order')
def get_verify_cart_info_by_order(request, order_id: str):
    current_user_id(request)
    return success(PosOrderService.verify_cart_info(order_id, {}))


@router.put('/order/write_off/{order_id}', response=PosOrderResponseSchema, summary='POS write off order')
def write_off_order(request, order_id: str, data: dict | None = None):
    return success(PosOrderService.write_off_order(order_id, current_user_id(request), request_json(request, data)), 'write off success')


@router.get('/order/cashier/cashier_scan', response=PosPaymentMethodListResponseSchema, summary='Payment methods')
def get_cashier_scan_payment_methods(request):
    current_user_id(request)
    return success(POS_PAYMENT_METHODS)


@router.post('/order/coupon_list/{uid}', response=PosCouponListResponseSchema, summary='Cashier coupon list')
def get_coupon_list(request, uid: str, data: dict | None = None):
    current_user_id(request)
    payload = request_json(request, data)
    client_id = payload.get('client_id') or payload.get('uid') or uid
    if client_id in ('', '0', 0, None):
        return success([])
    cart_ids = payload.get('cart_id') or payload.get('cart_ids') or []
    if isinstance(cart_ids, (str, int)):
        cart_ids = [cart_ids]
    cart_total = None
    if cart_ids:
        from .pos_service import PosCartService

        computed = PosCartService.compute(current_user_id(request), [str(x) for x in cart_ids], client_id=str(client_id))
        cart_total = computed.get('totalPrice')
    from .pos_service import PosCouponService
    from decimal import Decimal

    return success(
        PosCouponService.list_for_member(
            str(client_id),
            cart_total=Decimal(str(cart_total)) if cart_total is not None else None,
            only_valid=True,
        )
    )