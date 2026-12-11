#!/usr/bin/env python
# -*- coding: utf-8 -*-

from django.core.paginator import Paginator
from ninja import Router

from core.erp.finance_model import Receipt
from core.pos.pos_model import PosCoupon, PosOrder, PosPointsRecord, PosRefund

from .api_common import POS_MENU_ITEMS, current_user_id, success
from .pos_service import PosCashierService

router = Router()


def _paginate_items(items, page: int, limit: int):
    page = max(int(page or 1), 1)
    limit = max(int(limit or 10), 1)
    paginator = Paginator(items, limit)
    current_page = paginator.get_page(page)
    return {
        'list': list(current_page.object_list),
        'count': paginator.count,
        'page': current_page.number,
        'limit': limit,
    }


def _order_records(uid: str, page: int, limit: int):
    queryset = (
        PosOrder.objects.filter(client_id=uid, is_deleted=False)
        .prefetch_related('items')
        .order_by('-order_date', '-sys_create_datetime')
    )
    items = []
    for order in queryset:
        total_num = sum(float(item.quantity or 0) for item in order.items.all())
        items.append(
            {
                'id': order.id,
                'order_id': order.id,
                'order_number': order.number,
                'order_status': order.order_status,
                'order_status_display': order.get_order_status_display(),
                'total_num': total_num,
                'total_price': float(order.total_amount or 0),
                'pay_price': float(order.received_amount or 0),
                'pay_time': order.order_date.isoformat() if order.order_date else '',
                'remark': order.remark or '',
            }
        )
    return _paginate_items(items, page, limit)


def _points_records(uid: str, page: int, limit: int):
    queryset = (
        PosPointsRecord.objects.filter(client_id=uid, is_deleted=False)
        .select_related('pos_order')
        .order_by('-sys_create_datetime')
    )
    items = [
        {
            'id': record.id,
            'source_name': record.pos_order.number if record.pos_order else '手工调整',
            'record_type': record.record_type,
            'record_type_display': record.get_record_type_display(),
            'points_change': record.points_change,
            'points_before': record.points_before,
            'points_after': record.points_after,
            'created_at': record.sys_create_datetime.isoformat() if record.sys_create_datetime else '',
            'remark': record.remark or '',
        }
        for record in queryset
    ]
    return _paginate_items(items, page, limit)


def _coupon_records(uid: str, page: int, limit: int):
    queryset = PosCoupon.objects.filter(client_id=uid, is_deleted=False).order_by('-sys_create_datetime')
    items = []
    for coupon in queryset:
        items.append(
            {
                'id': coupon.id,
                'name': coupon.name,
                'coupon_type': coupon.coupon_type,
                'coupon_type_display': coupon.get_coupon_type_display(),
                'discount_value': float(coupon.discount_value or 0),
                'min_amount': float(coupon.min_amount or 0),
                'valid_period': f'{coupon.start_date:%Y-%m-%d %H:%M} ~ {coupon.end_date:%Y-%m-%d %H:%M}',
                'status_display': '有效' if coupon.is_valid() else '已失效',
                'received_time': coupon.sys_create_datetime.isoformat() if coupon.sys_create_datetime else '',
            }
        )
    return _paginate_items(items, page, limit)


def _balance_change_records(uid: str, page: int, limit: int):
    from core.pos.pos_model import PosBalanceRecord

    records = (
        PosBalanceRecord.objects.filter(client_id=uid, is_deleted=False)
        .order_by('-sys_create_datetime')
    )
    items = []
    action_map = {
        'recharge': '充值',
        'consume': '消费',
        'refund': '退款退回',
        'adjust': '调整',
        'bonus': '充值赠送',
    }
    for record in records:
        items.append(
            {
                'id': str(record.id),
                'action': action_map.get(record.change_type, record.change_type),
                'change_type': record.change_type,
                'change_amount': float(record.change_amount or 0),
                'balance_before': float(record.balance_before or 0),
                'balance_after': float(record.balance_after or 0),
                'reference_no': record.reference_no or '',
                'status_display': '成功',
                'created_at': record.sys_create_datetime.isoformat() if record.sys_create_datetime else '',
                'remark': record.remark or '',
            }
        )
    return _paginate_items(items, page, limit)


def _visit_records(uid: str, page: int, limit: int):
    orders = (
        PosOrder.objects.filter(client_id=uid, is_deleted=False)
        .prefetch_related('items__goods')
        .order_by('-order_date', '-sys_create_datetime')
    )
    items = []
    for order in orders:
        for item in order.items.all():
            goods = item.goods
            items.append(
                {
                    'id': f'order-item-{item.id}',
                    'name': getattr(goods, 'name', '') or '-',
                    'goods_number': getattr(goods, 'number', '') or '-',
                    'quantity': float(item.quantity or 0),
                    'amount': float(item.total_amount or 0),
                    'created_at': order.order_date.isoformat() if order.order_date else '',
                    'source': '购买',
                }
            )
    items.sort(key=lambda item: item['created_at'], reverse=True)
    return _paginate_items(items, page, limit)


def _guide_change_records(uid: str, page: int, limit: int):
    orders = (
        PosOrder.objects.filter(client_id=uid, is_deleted=False)
        .select_related('cashier')
        .order_by('-order_date', '-sys_create_datetime')
    )
    refunds = (
        PosRefund.objects.filter(pos_order__client_id=uid, is_deleted=False)
        .select_related('refunded_by', 'pos_order')
        .order_by('-refund_time', '-sys_create_datetime')
    )

    items = []
    for order in orders:
        cashier = getattr(order, 'cashier', None)
        items.append(
            {
                'id': f'order-{order.id}',
                'operator_id': str(order.cashier_id) if order.cashier_id else '-',
                'operator_name': getattr(cashier, 'name', None) or getattr(cashier, 'username', None) or '-',
                'change_type': '销售单',
                'reference_no': order.number,
                'created_at': order.order_date.isoformat() if order.order_date else '',
            }
        )
    for refund in refunds:
        refunded_by = getattr(refund, 'refunded_by', None)
        items.append(
            {
                'id': f'refund-{refund.id}',
                'operator_id': str(refund.refunded_by_id) if refund.refunded_by_id else '-',
                'operator_name': getattr(refunded_by, 'name', None) or getattr(refunded_by, 'username', None) or '-',
                'change_type': '退货单',
                'reference_no': refund.refund_number,
                'created_at': refund.refund_time.isoformat() if refund.refund_time else '',
            }
        )

    items.sort(key=lambda item: item['created_at'], reverse=True)
    return _paginate_items(items, page, limit)


def _empty_records(uid: str, record_type: str, page: int, limit: int):
    return {
        'list': [],
        'count': 0,
        'page': page,
        'limit': limit,
        'uid': uid,
        'type': record_type,
    }


@router.post('/user/info', response=dict, summary='获取 POS 用户信息')
def get_pos_user_info(request):
    cashier = PosCashierService.current_cashier(current_user_id(request))
    return success({'id': cashier['id'], 'username': cashier['account'], 'realName': cashier['staff_name'], 'avatar': cashier['avatar']})


@router.post('/user/menu', response=dict, summary='获取 POS 菜单')
def get_pos_user_menu(request):
    current_user_id(request)
    return success(POS_MENU_ITEMS)


@router.get('/user/cashier_info', response=dict, summary='当前收银员信息')
@router.get('/user/cashier_info ', response=dict, summary='当前收银员信息兼容')
def get_cashier_info(request):
    return success(PosCashierService.current_cashier(current_user_id(request)))


@router.get('/user/cashier_list', response=dict, summary='收银员列表')
def get_cashier_list(request):
    return success(PosCashierService.cashier_list(current_user_id(request)))


@router.post('/user/user_Info', response=dict, summary='获取收银台用户信息')
def get_cashier_user_info(request):
    cashier = PosCashierService.current_cashier(current_user_id(request))
    return success({'id': cashier['id'], 'username': cashier['account'], 'realName': cashier['staff_name'], 'avatar': cashier['avatar']})


@router.get('/user/record/{uid}', response=dict, summary='用户记录')
def get_user_record(request, uid: str, type: str = '', page: int = 1, limit: int = 10):
    current_user_id(request)
    type_map = {
        'order': _order_records,
        'integral': _points_records,
        'coupon': _coupon_records,
        'balance_change': _balance_change_records,
        'visit': _visit_records,
        'spread_change': _guide_change_records,
    }
    payload = type_map.get(type, lambda _uid, _page, _limit: _empty_records(_uid, type, _page, _limit))(uid, page, limit)
    payload['uid'] = uid
    payload['type'] = type
    return success(payload)


@router.get('/order/cashier/staff', response=dict, summary='店员列表')
def get_cashier_staff(request):
    staff = PosCashierService.cashier_list(current_user_id(request))['staffList']
    return success(staff)
