from datetime import datetime
from typing import Optional

from ninja import Router, Schema

from .api_common import current_user_id, success
from .pos_schema import (
    PosCustomerCreateSchema,
    PosCustomerListResponseSchema,
    PosCustomerResponseSchema,
    PosCustomerSwitchResponseSchema,
    PosCustomerUpdateSchema,
)
from .pos_service import PosCustomerService

router = Router()


@router.get('/customer/search', response=PosCustomerListResponseSchema, summary='搜索顾客')
def search_customer(request, keyword: str = '', page: int = 1, limit: int = 10):
    current_user_id(request)
    return success(PosCustomerService.search(keyword, page, limit))


@router.get('/customer/basic-info/{client_id}', response=PosCustomerResponseSchema, summary='获取顾客基础信息')
def get_customer_basic_info(request, client_id: str):
    current_user_id(request)
    return success(PosCustomerService.get_basic(client_id))


@router.get('/customer/detail-info/{client_id}', response=PosCustomerResponseSchema, summary='获取顾客详情')
def get_customer_detail_info(request, client_id: str):
    current_user_id(request)
    return success(PosCustomerService.get_detail(client_id))


@router.get('/customer/template/{customer_id}', response=dict, summary='获取顾客表单模板')
def get_customer_template(request, customer_id: str):
    current_user_id(request)
    return success([
        {
            'itemName': 'customer.baseInfo',
            'list': [
                {
                    'field': 'name',
                    'label': 'customer.lastName',
                    'type': 'text',
                    'value': '',
                    'span': 2,
                    'rules': [{'required': True, 'message': 'customer.required'}],
                },
                {
                    'field': 'phone',
                    'label': 'customer.phoneNumber',
                    'type': 'phone',
                    'value': '',
                    'span': 2,
                    'rules': [{'required': True, 'message': 'customer.required'}],
                    'options': [{'label': '+86', 'value': '+86'}],
                },
                {
                    'field': 'email',
                    'label': 'customer.email',
                    'type': 'text',
                    'value': '',
                    'span': 2,
                    'rules': [],
                },
                {
                    'field': 'contact',
                    'label': 'customer.givenName',
                    'type': 'text',
                    'value': '',
                    'span': 2,
                    'rules': [],
                },
                {
                    'field': 'address',
                    'label': 'customer.address',
                    'type': 'text',
                    'value': '',
                    'span': 4,
                    'rules': [],
                },
                {
                    'field': 'remark',
                    'label': 'customer.remark',
                    'type': 'text',
                    'value': '',
                    'span': 4,
                    'rules': [],
                },
            ],
        }
    ])


@router.post('/customer/create', response=PosCustomerResponseSchema, summary='创建顾客')
def create_customer(request, data: PosCustomerCreateSchema):
    current_user_id(request)
    return success(PosCustomerService.create_customer(data.model_dump()), '创建成功')


@router.post('/customer/update', response=PosCustomerResponseSchema, summary='更新顾客')
def update_customer(request, data: PosCustomerUpdateSchema):
    current_user_id(request)
    payload = data.model_dump(exclude_none=True)
    if payload.get('birthday'):
        payload['birthday'] = datetime.strptime(payload['birthday'], '%Y-%m-%d').date()
    client_id = payload.pop('client_id')
    return success(PosCustomerService.update_customer(client_id, payload), '更新成功')


class PosCustomerSwitchRequestSchema(Schema):
    uid: Optional[str | int] = None
    to_uid: Optional[str | int] = None
    is_tourist: int = 0


@router.post('/customer/switch/{cashier_id}', response=PosCustomerSwitchResponseSchema, summary='切换顾客')
@router.post('/user/switch/{cashier_id}', response=PosCustomerSwitchResponseSchema, summary='切换顾客兼容接口')
def switch_customer(request, cashier_id: str, data: PosCustomerSwitchRequestSchema):
    current_user_id(request)
    return success(
        {
            'cashier_id': cashier_id,
            'uid': data.uid,
            'to_uid': data.to_uid,
            'is_tourist': data.is_tourist,
        },
        '切换成功',
    )
