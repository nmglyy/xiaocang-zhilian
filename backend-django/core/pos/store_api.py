#!/usr/bin/env python
# -*- coding: utf-8 -*-

from typing import List, Optional

from django.shortcuts import get_object_or_404
from ninja import Query, Router, Schema
from ninja.pagination import paginate

from common.fu_crud import create, delete, retrieve, update
from common.fu_pagination import MyPagination

from .api_common import current_user_id, success
from .pos_service import PosCashierService, PosOrderService
from .store_model import PosStore
from .store_schema import PosStoreFilters, PosStoreSchemaIn, PosStoreSchemaOut

router = Router()


STORE_RELATED = (
    "warehouse",
    "cash_account",
    "wechat_account",
    "alipay_account",
)


def _store_queryset():
    return PosStore.objects.select_related(*STORE_RELATED).prefetch_related("users")


def _resolve_store_for_user(user_id: str, store_id: Optional[str] = None):
    return PosOrderService.resolve_store(user_id=user_id, store_id=store_id)


def _serialize_store_info(store: PosStore, cashier: dict) -> dict:
    return {
        'store_id': str(store.id),
        'store_name': store.name,
        'store_logo': store.logo or cashier['avatar'],
        'currency': store.currency or 'CNY',
        'role': 'admin' if cashier['is_admin'] else 'cashier',
        'warehouse_id': str(store.warehouse_id) if store.warehouse_id else None,
        'phone': store.phone or '',
        'address': store.address or '',
        'store_code': store.code,
        'cash_account_id': str(store.cash_account_id) if store.cash_account_id else None,
        'wechat_account_id': str(store.wechat_account_id) if store.wechat_account_id else None,
        'alipay_account_id': str(store.alipay_account_id) if store.alipay_account_id else None,
    }


@router.get('/store/info', response=dict, summary='POS 门店信息')
def get_store_info(request):
    user_id = current_user_id(request)
    cashier = PosCashierService.current_cashier(user_id)
    store = _resolve_store_for_user(user_id)

    if store:
        return success(_serialize_store_info(store, cashier))

    return success(
        {
            'store_id': cashier['store_id'],
            'store_name': 'POS Store',
            'store_logo': cashier['avatar'],
            'currency': 'CNY',
            'role': 'admin' if cashier['is_admin'] else 'cashier',
            'warehouse_id': None,
            'phone': '',
            'address': '',
            'store_code': '',
            'cash_account_id': None,
            'wechat_account_id': None,
            'alipay_account_id': None,
        }
    )


class StoreSwitchSchema(Schema):
    store_id: str


@router.post('/store/switch', response=dict, summary='切换当前 POS 门店')
def switch_store(request, data: StoreSwitchSchema):
    user_id = current_user_id(request)
    cashier = PosCashierService.current_cashier(user_id)
    try:
        store = PosOrderService.switch_store(user_id, data.store_id)
    except ValueError as exc:
        return {"code": 400, "msg": str(exc), "data": None}
    return success(_serialize_store_info(store, cashier))


@router.get('/store/recharge_info', response=dict, summary='门店充值配置')
def get_recharge_info(request):
    user_id = current_user_id(request)
    store = _resolve_store_for_user(user_id)
    from .pos_service import PosBalanceService

    return success(PosBalanceService.serialize_recharge_info(store))


class StoreRechargeSchema(Schema):
    uid: Optional[str] = None
    client_id: Optional[str] = None
    price: Optional[float] = None
    amount: Optional[float] = None
    total_price: Optional[float] = None
    ids: Optional[str] = None
    package_id: Optional[str] = None
    pay_type: Optional[str] = "cash"
    give_money: Optional[float] = None
    remark: Optional[str] = None


@router.post('/store/recharge', response=dict, summary='会员储值充值')
def store_recharge(request, data: StoreRechargeSchema):
    user_id = current_user_id(request)
    store = _resolve_store_for_user(user_id)
    client_id = data.client_id or data.uid
    if not client_id:
        return {"code": 400, "msg": "member required", "data": None}
    amount = data.price if data.price is not None else data.amount
    if amount is None:
        amount = data.total_price
    package_id = data.package_id or data.ids
    try:
        from .pos_service import PosBalanceService

        result = PosBalanceService.recharge(
            client_id=str(client_id),
            amount=amount or 0,
            user_id=user_id,
            store=store,
            package_id=package_id,
            pay_type=data.pay_type or "cash",
            bonus=data.give_money,
            remark=data.remark,
        )
    except ValueError as exc:
        return {"code": 400, "msg": str(exc), "data": None}
    return success(result, "recharge success")


@router.post('/pos-store', response=PosStoreSchemaOut, summary='创建POS门店')
def create_pos_store(request, data: PosStoreSchemaIn):
    # 将Pydantic模型转换为字典，并移除ManyToMany字段
    data_dict = data.dict()
    user_ids = data_dict.pop('user_ids', [])  # 提取并移除 user_ids，因为模型不接受此参数
    # 创建POS门店实例
    instance = create(request, data_dict, PosStore)
    # 设置关联的用户
    if user_ids:
        instance.users.set(user_ids)
    return _store_queryset().get(id=instance.id)


@router.delete('/pos-store/{store_id}', response=PosStoreSchemaOut, summary='删除POS门店')
def delete_pos_store(request, store_id: str):
    instance = delete(store_id, PosStore)
    return instance


@router.put('/pos-store/{store_id}', response=PosStoreSchemaOut, summary='更新POS门店')
def update_pos_store(request, store_id: str, data: PosStoreSchemaIn):
    # 将Pydantic模型转换为字典，并移除ManyToMany字段
    data_dict = data.dict()
    user_ids = data_dict.pop('user_ids', None)  # 提取并移除 user_ids，因为模型不接受此参数
    # 更新POS门店实例
    instance = update(request, store_id, data_dict, PosStore)
    # 设置关联的用户
    if user_ids is not None:
        instance.users.set(user_ids or [])
    return _store_queryset().get(id=instance.id)


@router.get('/pos-store/{store_id}', response=PosStoreSchemaOut, summary='获取POS门店详情')
def get_pos_store(request, store_id: str):
    return get_object_or_404(_store_queryset(), id=store_id)


@router.get('/pos-store', response=List[PosStoreSchemaOut], summary='获取POS门店列表')
@paginate(MyPagination)
def list_pos_store(request, filters: PosStoreFilters = Query(...)):
    return retrieve(request, PosStore, filters).select_related(*STORE_RELATED).prefetch_related('users')


@router.get('/pos-store-options', response=List[PosStoreSchemaOut], summary='获取POS门店选项')
def list_pos_store_options(request):
    return _store_queryset().filter(is_active=True)


@router.get('/pos-stores/all', response=List[PosStoreSchemaOut], summary='获取所有POS门店')
def list_all_pos_store(request):
    return _store_queryset().all()
