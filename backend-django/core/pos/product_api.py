#!/usr/bin/env python
# -*- coding: utf-8 -*-

from typing import Optional

from ninja import Router

from .api_common import current_user_id, success
from .pos_schema import PosScanCodeSchema
from .pos_service import PosOrderService, PosProductService

router = Router()


def _current_warehouse_id(user_id: str, store_id: Optional[str] = None) -> Optional[str]:
    return PosOrderService._warehouse_id_from_store(store_id=store_id, user_id=user_id)


def _client_id_from_uid(uid: Optional[str]) -> Optional[str]:
    if uid in (None, "", "0"):
        return None
    return str(uid)


@router.get("/product/get_one_category", response=dict, summary="商品分类")
def get_product_category(request):
    current_user_id(request)
    return success(PosProductService.get_categories())


@router.get("/product/get_list", response=dict, summary="商品列表")
def get_product_list(
    request,
    page: int = 1,
    limit: int = 20,
    keyword: str = "",
    category_id: str = None,
    uid: str = None,
    staff_id: str = None,
    store_id: str = None,
    client_id: str = None,
):
    user_id = current_user_id(request)
    warehouse_id = _current_warehouse_id(user_id, store_id=store_id)
    member_id = client_id or _client_id_from_uid(uid)
    return success(
        PosProductService.list_products(
            page,
            limit,
            keyword=keyword,
            category_id=category_id,
            warehouse_id=warehouse_id,
            client_id=member_id,
        )
    )


@router.get("/product/v2/get_list", response=dict, summary="商品列表 V2")
def get_product_list_v2(
    request,
    page: int = 1,
    size: int = 20,
    keyword: str = "",
    category_id: str = None,
    store_id: str = None,
    client_id: str = None,
    uid: str = None,
):
    user_id = current_user_id(request)
    warehouse_id = _current_warehouse_id(user_id, store_id=store_id)
    member_id = client_id or _client_id_from_uid(uid)
    return success(
        PosProductService.list_products_v2(
            page,
            size,
            keyword=keyword,
            category_id=category_id,
            warehouse_id=warehouse_id,
            client_id=member_id,
        )
    )


@router.get("/product/get_info/{goods_id}/{user_id}", response=dict, summary="商品详情")
def get_product_detail(request, goods_id: str, user_id: str, store_id: str = None, client_id: str = None):
    auth_user_id = current_user_id(request)
    warehouse_id = _current_warehouse_id(auth_user_id, store_id=store_id)
    member_id = client_id or _client_id_from_uid(user_id)
    return success(
        PosProductService.get_product_detail(goods_id, warehouse_id=warehouse_id, client_id=member_id)
    )


@router.get("/product/get_attr/{goods_id}/{user_id}", response=dict, summary="商品规格")
def get_product_attr(request, goods_id: str, user_id: str, store_id: str = None, client_id: str = None):
    auth_user_id = current_user_id(request)
    warehouse_id = _current_warehouse_id(auth_user_id, store_id=store_id)
    member_id = client_id or _client_id_from_uid(user_id)
    return success(
        PosProductService.get_product_detail(goods_id, warehouse_id=warehouse_id, client_id=member_id)
    )


@router.post("/order/cashier/code", response=dict, summary="扫码识别商品")
def scan_code_auto_parse(request, data: PosScanCodeSchema):
    user_id = current_user_id(request)
    warehouse_id = _current_warehouse_id(user_id)
    payload = PosProductService.scan_code(
        data.code,
        warehouse_id=warehouse_id,
        client_id=getattr(data, "client_id", None),
    )
    if payload is None:
        return {"code": 404, "msg": "商品不存在", "data": None}
    return success(payload)
