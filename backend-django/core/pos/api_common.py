#!/usr/bin/env python
# -*- coding: utf-8 -*-

import json

from ninja.errors import HttpError


POS_MENU_ITEMS = [
    {"id": "cashier", "name": "menu.cashier", "title": "收银台", "path": "/cashier", "icon": "icon-gift", "type": "menu", "order": 1, "children": []},
    {"id": "pending", "name": "menu.pendingOrder", "title": "挂单", "path": "/pending-order", "icon": "icon-drive-file", "type": "menu", "order": 2, "children": []},
    {"id": "order", "name": "menu.order", "title": "订单", "path": "/order", "icon": "icon-bookmark", "type": "menu", "order": 3, "children": []},
    {"id": "writeoff", "name": "menu.redeem-coupon", "title": "核销", "path": "/redeem-coupon", "icon": "icon-check-square", "type": "menu", "order": 4, "children": []},
    {"id": "refund", "name": "menu.refund", "title": "退款", "path": "/refund", "icon": "icon-rotate-left", "type": "menu", "order": 5, "children": []},
]


POS_PAYMENT_METHODS = [
    {"id": "1", "name": "支付宝/微信", "code": "alipayWechat", "icon": "wallet"},
    {"id": "2", "name": "银行卡", "code": "creditCard", "icon": "bank-card"},
    {"id": "3", "name": "现金", "code": "cash", "icon": "safe"},
    {"id": "4", "name": "余额支付", "code": "yue", "icon": "storage"},
]


def success(data=None, msg: str = "success") -> dict:
    return {"code": 200, "msg": msg, "data": data}


def current_user_id(request) -> str:
    if not getattr(request, "auth", None):
        raise HttpError(401, "Unauthorized")
    return str(request.auth.id)


def request_json(request, payload=None) -> dict:
    if payload is not None:
        return payload
    if not getattr(request, "body", None):
        return {}
    try:
        return json.loads(request.body.decode("utf-8") or "{}")
    except (TypeError, ValueError, UnicodeDecodeError):
        return {}
