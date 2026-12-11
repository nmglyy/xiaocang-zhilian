#!/usr/bin/env python
# -*- coding: utf-8 -*-

from ninja import Router, Schema
from ninja.errors import HttpError
from typing import Optional

from .api_common import current_user_id, success
from .pos_schema import (
    PosCartComputeResponseSchema,
    PosCartCreateSchema,
    PosCartDeleteResponseSchema,
    PosCartListResponseSchema,
    PosCartQuantityResponseSchema,
    PosCartSetResponseSchema,
    PosCartUpdateSchema,
    PosComputeCartSchema,
    PosDeleteCartSchema,
)
from .pos_service import PosCartService

router = Router()


@router.post('/cart/set_cart/{uid}', response=PosCartSetResponseSchema, summary='添加购物车')
def set_cart(request, uid: str, data: PosCartCreateSchema):
    try:
        payload = data.model_dump(exclude_none=True)
        return success(PosCartService.add_to_cart(current_user_id(request), payload), '添加成功')
    except ValueError as exc:
        raise HttpError(400, str(exc))


@router.get('/cart/get_cart/{uid}/{staff_id}', response=PosCartListResponseSchema, summary='购物车信息')
def get_cart(request, uid: str, staff_id: str, client_id: str = None, tourist_uid: str = None):
    return success(PosCartService.get_cart_response(current_user_id(request), staff_id, tourist_uid=tourist_uid, client_id=client_id))


@router.put('/cart/set_cart_num/{uid}', response=PosCartQuantityResponseSchema, summary='购物车数量')
def set_cart_num(request, uid: str, data: PosCartUpdateSchema):
    cart_id = data.id or data.cart_id
    number = data.number or int(data.quantity or 1)
    return success(PosCartService.update_cart_quantity(current_user_id(request), cart_id, number), '更新成功')


@router.put('/cart/change_cart', response=PosCartQuantityResponseSchema, summary='修改购物车规格')
def change_cart(request, data: PosCartUpdateSchema):
    cart_id = data.cart_id or data.id
    return success(PosCartService.change_cart(current_user_id(request), cart_id, number=data.number), '更新成功')


class PosCartChangePriceSchema(Schema):
    cart_id: Optional[str] = None
    id: Optional[str] = None
    unit_price: float
    auth_account: Optional[str] = None
    manager_account: Optional[str] = None
    account: Optional[str] = None
    auth_password: Optional[str] = None
    manager_password: Optional[str] = None
    auth_code: Optional[str] = None
    password: Optional[str] = None


@router.put('/cart/change_price', response=dict, summary='购物车改价（需店长授权）')
def change_cart_price(request, data: PosCartChangePriceSchema):
    cart_id = data.cart_id or data.id
    if not cart_id:
        raise HttpError(400, "cart_id required")
    payload = data.model_dump(exclude_none=True) if hasattr(data, "model_dump") else {}
    try:
        result = PosCartService.change_price(
            current_user_id(request),
            str(cart_id),
            data.unit_price,
            payload,
        )
    except ValueError as exc:
        raise HttpError(400, str(exc))
    return success(result, '改价成功')


@router.delete('/cart/del_cart/{uid}', response=PosCartDeleteResponseSchema, summary='删除购物车')
def del_cart(request, uid: str, data: PosDeleteCartSchema):
    ids = data.ids or ([data.id] if data.id else [])
    PosCartService.delete_cart_items(current_user_id(request), ids)
    return success({}, '删除成功')


@router.post('/order/compute/{uid}', response=PosCartComputeResponseSchema, summary='试算购物车金额')
def compute_order(request, uid: str, data: PosComputeCartSchema):
    client_id = None
    if uid not in {'', '0', None}:
        # DAOKE may pass member uid in path for pricing context.
        client_id = uid
    payload = data.model_dump(exclude_none=True) if hasattr(data, 'model_dump') else {}
    client_id = payload.get('client_id') or client_id
    return success(
        PosCartService.compute(
            current_user_id(request),
            data.cart_id,
            client_id=client_id,
            coupon=bool(payload.get('coupon')),
            coupon_id=payload.get('coupon_id'),
        )
    )
