#!/usr/bin/env python
# -*- coding: utf-8 -*-

from decimal import Decimal
from typing import List, Optional

from ninja import Schema


class PosCustomerCreateSchema(Schema):
    name: str
    phone: Optional[str] = None
    email: Optional[str] = None
    contact: Optional[str] = None
    address: Optional[str] = None
    birthday: Optional[str] = None
    level: Optional[str] = None
    remark: Optional[str] = None


class PosCustomerUpdateSchema(Schema):
    client_id: str
    name: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None
    contact: Optional[str] = None
    address: Optional[str] = None
    birthday: Optional[str] = None
    level: Optional[str] = None
    remark: Optional[str] = None


class PosCartCreateSchema(Schema):
    goods_id: Optional[str] = None
    quantity: Optional[float] = None
    unit_price: Optional[Decimal] = None
    client_id: Optional[str] = None
    discount_rate: float = 0
    points_used: int = 0
    coupon_id: Optional[str | int] = None

    productId: Optional[str | int] = None
    cartNum: Optional[int] = None
    uniqueId: Optional[str | int] = None
    staff_id: Optional[str | int] = None
    tourist_uid: Optional[str | int] = None
    new: Optional[int] = None
    seckillId: Optional[str | int] = None
    cartId: Optional[str | int | List[str] | List[int]] = None


class PosCartUpdateSchema(Schema):
    id: Optional[str] = None
    quantity: Optional[float] = None
    unit_price: Optional[Decimal] = None
    discount_rate: Optional[float] = None

    cart_id: Optional[str] = None
    product_id: Optional[str] = None
    unique: Optional[str] = None
    number: Optional[int] = None


class PosDeleteCartSchema(Schema):
    id: Optional[str] = None
    ids: Optional[List[str]] = None


class PosComputeCartSchema(Schema):
    cart_id: List[str | int]
    coupon: bool = False
    coupon_id: Optional[str | int] = None
    integral: bool = False
    client_id: Optional[str] = None


class PosScanCodeSchema(Schema):
    code: str
    client_id: Optional[str] = None


class PosUserInfoSchema(Schema):
    id: str
    username: str
    realName: str
    avatar: Optional[str] = None


class PosMenuItemSchema(Schema):
    id: str
    name: str
    title: str
    path: str
    icon: Optional[str] = None
    type: str
    order: int
    children: Optional[List["PosMenuItemSchema"]] = None


class PosSuccessSchema(Schema):
    code: int
    msg: str


class PosEmptyDataSchema(Schema):
    pass


class PosCustomerInfoSchema(Schema):
    uid: str
    id: str
    full_name: str
    nickname: str
    phone: str
    phone_no: str
    email: str
    avatar: Optional[str] = None
    balance: float
    now_money: float
    integral: int
    tourist_uid: int
    level: str
    contact: str
    address: str
    remark: str
    last_name: Optional[str] = None
    birthday: Optional[str] = None
    sex: Optional[str] = None
    country: Optional[str] = None
    city: Optional[str] = None
    district: Optional[str] = None
    post_code: Optional[str] = None
    addres: Optional[str] = None
    agreeded: Optional[str] = None


class PosCustomerListDataSchema(Schema):
    list: List[PosCustomerInfoSchema]
    count: int


class PosCustomerListResponseSchema(PosSuccessSchema):
    data: PosCustomerListDataSchema


class PosCustomerResponseSchema(PosSuccessSchema):
    data: PosCustomerInfoSchema


class PosCustomerSwitchDataSchema(Schema):
    cashier_id: str
    uid: Optional[str | int] = None
    to_uid: Optional[str | int] = None
    is_tourist: int


class PosCustomerSwitchResponseSchema(PosSuccessSchema):
    data: PosCustomerSwitchDataSchema


class PosCartProductInfoSchema(Schema):
    id: str
    store_name: str
    product_name: str
    price: float
    image: Optional[str] = None
    code: str


class PosCartAttrInfoSchema(Schema):
    image: Optional[str] = None
    suk: str
    unique: str
    price: float
    code: str
    weight: str


class PosCartItemSchema(Schema):
    id: str
    cart_num: int
    tourist_uid: int
    staff_id: str
    productInfo: PosCartProductInfoSchema
    attrInfo: PosCartAttrInfoSchema


class PosCartSetDataSchema(Schema):
    cartId: str
    item: PosCartItemSchema


class PosCartSetResponseSchema(PosSuccessSchema):
    data: PosCartSetDataSchema


class PosCartGroupSchema(Schema):
    id: str
    cart: List[PosCartItemSchema]


class PosCartListDataSchema(Schema):
    valid: List[PosCartGroupSchema]
    count: int


class PosCartListResponseSchema(PosSuccessSchema):
    data: PosCartListDataSchema


class PosCartQuantityDataSchema(Schema):
    cartId: str
    cart_num: int


class PosCartQuantityResponseSchema(PosSuccessSchema):
    data: PosCartQuantityDataSchema


class PosCartDeleteResponseSchema(PosSuccessSchema):
    data: PosEmptyDataSchema


class PosCartComputeDataSchema(Schema):
    totalPrice: float
    payPrice: float
    retailPrice: float = 0
    memberSaving: float = 0
    order_sn: str
    cartIds: List[str]


class PosCartComputeResponseSchema(PosSuccessSchema):
    data: PosCartComputeDataSchema


class PosStatusNameSchema(Schema):
    status_name: str


class PosOrderAttrInfoSchema(Schema):
    image: Optional[str] = None
    suk: str = ""
    price: float = 0
    weight: str = ""
    code: str = ""


class PosOrderProductInfoSchema(Schema):
    id: str = ""
    store_name: str = ""
    product_name: str = ""
    price: float = 0
    image: Optional[str] = None
    code: str = ""


class PosOrderItemSchema(Schema):
    id: str
    cart_num: int = 0
    attrInfo: PosOrderAttrInfoSchema
    productInfo: PosOrderProductInfoSchema


class PosOrderWrappedItemSchema(Schema):
    cart_info: PosOrderItemSchema


class PosOrderSummarySchema(Schema):
    id: str
    order_id: str
    uid: str | int = 0
    tourist_uid: int = 0
    nickname: str = ""
    avatar: Optional[str] = None
    price: float = 0
    total_price: float = 0
    pay_price: float = 0
    payable_amount: float = 0
    paid_amount: float = 0
    remaining_amount: float = 0
    order_status: str = ""
    total_num: int = 0
    integral: int = 0
    now_money: float = 0
    mark: str = ""
    remark: str = ""
    add_time: str = ""
    # Pydantic 会丢弃以下划线开头的字段名，改用公开字段并在序列化时双写兼容
    add_time_label: str = ""
    info: List[PosOrderWrappedItemSchema] = []
    status_name: PosStatusNameSchema | dict | str = {"status_name": ""}
    pay_type_name: str = ""
    plat_name: str = ""
    pink_name: str = ""
    refund_status: int = 0
    refunded_price: float = 0
    clerk_name: str = ""
    cart_id: str = ""
    store_order_sn: str = ""


class PosOrderDetailSchema(PosOrderSummarySchema):
    phone: str = ""
    user_phone: str = ""
    user_address: str = ""
    real_name: str = ""
    promotions_price: float = 0
    use_integral: int = 0
    vip_price: float = 0
    pay_time_label: str = ""
    pay_type_label: str = ""
    cartInfo: List[PosOrderItemSchema] = []
    orderInfo: dict = {}


class PosOrderListDataSchema(Schema):
    list: List[PosOrderSummarySchema]
    count: int


class PosOrderListResponseSchema(PosSuccessSchema):
    data: PosOrderListDataSchema


class PosOrderResponseSchema(PosSuccessSchema):
    data: PosOrderDetailSchema


class PosOrderSummaryResponseSchema(PosSuccessSchema):
    data: PosOrderSummarySchema


class PosRefundSummarySchema(Schema):
    id: str
    refund_id: str
    refund_order_id: str
    order_id: str
    uid: str | int
    nickname: str
    avatar: Optional[str] = None
    integral: int
    now_money: float
    remark: str
    refund_price: float
    refunded_price: float
    total_num: int
    add_time: str
    status_name: PosStatusNameSchema
    cartInfo: List[PosOrderItemSchema]
    clerk_name: str
    orderInfo: dict


class PosRefundListDataSchema(Schema):
    list: List[PosRefundSummarySchema]
    count: int
    conditions: List[dict]


class PosRefundListResponseSchema(PosSuccessSchema):
    data: PosRefundListDataSchema


class PosRefundResponseSchema(PosSuccessSchema):
    data: PosRefundSummarySchema


class PosOrderStatusRecordSchema(Schema):
    oid: str
    change_message: str
    change_time: str


class PosOrderStatusResponseSchema(PosSuccessSchema):
    data: List[PosOrderStatusRecordSchema]


class PosOrderSummaryPageDataSchema(Schema):
    data: List[PosOrderSummarySchema]
    count: int


class PosOrderSummaryPageResponseSchema(PosSuccessSchema):
    data: PosOrderSummaryPageDataSchema


class PosOptionalEmptyResponseSchema(PosSuccessSchema):
    data: Optional[PosEmptyDataSchema] = None


class PosVerifyCartInfoResponseSchema(PosSuccessSchema):
    data: List[PosOrderItemSchema]


class PosPaymentMethodSchema(Schema):
    id: str
    name: str
    code: str
    icon: str


class PosPaymentMethodListResponseSchema(PosSuccessSchema):
    data: List[PosPaymentMethodSchema]


class PosCouponListResponseSchema(PosSuccessSchema):
    data: List[dict]


class PosMessageItemSchema(Schema):
    id: str
    type: str
    title: str
    subTitle: str
    avatar: Optional[str] = None
    content: str
    create_time: str
    status: int
    messageType: int


class PosMessageListResponseSchema(PosSuccessSchema):
    data: List[PosMessageItemSchema]
