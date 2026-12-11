# -*- coding: utf-8 -*-
"""POS 团购核销 API（美团 + 抖音 + 套餐商品映射）。"""
from typing import Optional

from ninja import Router, Schema

from common.fu_auth import BearerAuth
from core.pos.groupon_service import (
    bind_deal_goods_from_writeoff,
    channel_status,
    consume_groupon_coupon,
    delete_deal_map,
    list_deal_maps,
    list_groupon_writeoffs,
    prepare_groupon_coupon,
    upsert_deal_map,
)

router = Router(auth=BearerAuth())


class PrepareSchema(Schema):
    code: str
    channel: Optional[str] = "meituan"


class ConsumeSchema(Schema):
    code: str
    channel: Optional[str] = "meituan"
    num: Optional[int] = 1
    writeoff_id: Optional[str] = None
    remark: Optional[str] = None


class DealMapSchema(Schema):
    channel: str
    deal_id: str
    goods_id: str
    quantity: Optional[float] = 1
    deal_title: Optional[str] = None
    remark: Optional[str] = None
    is_active: Optional[bool] = True


class BindGoodsSchema(Schema):
    """收银台查券后一键绑定本地商品（登录即可，无需后台菜单权限）。"""
    channel: str
    deal_id: str
    goods_id: str
    quantity: Optional[float] = 1
    deal_title: Optional[str] = None
    writeoff_id: Optional[str] = None


def success(data, msg: str = "操作成功"):
    return {"code": 200, "msg": msg, "data": data}


@router.get("/groupon/channels", response=dict, summary="团购核销渠道状态")
def get_groupon_channels(request):
    return success(channel_status())


@router.post("/groupon/prepare", response=dict, summary="团购验券准备（查券）")
def prepare_groupon(request, data: PrepareSchema):
    result = prepare_groupon_coupon(
        channel=data.channel or "meituan",
        code=data.code,
        operator=getattr(request, "auth", None),
    )
    return success(result, "验券成功")


@router.post("/groupon/consume", response=dict, summary="团购确认核销")
def consume_groupon(request, data: ConsumeSchema):
    result = consume_groupon_coupon(
        channel=data.channel or "meituan",
        code=data.code,
        num=data.num or 1,
        writeoff_id=data.writeoff_id or "",
        remark=data.remark or "",
        operator=getattr(request, "auth", None),
    )
    return success(result, "核销成功")


@router.get("/groupon/records", response=dict, summary="团购核销流水")
def groupon_records(request, channel: str = "", page: int = 1, limit: int = 20):
    return success(list_groupon_writeoffs(channel=channel, page=page, limit=limit))


@router.post("/groupon/bind-goods", response=dict, summary="收银台一键绑定套餐商品")
def bind_groupon_goods(request, data: BindGoodsSchema):
    result = bind_deal_goods_from_writeoff(
        channel=data.channel,
        deal_id=data.deal_id,
        goods_id=data.goods_id,
        quantity=data.quantity or 1,
        deal_title=data.deal_title or "",
        writeoff_id=data.writeoff_id or "",
    )
    return success(result, "绑定成功")


@router.get("/groupon/deal-map", response=dict, summary="团购套餐商品映射列表")
def deal_map_list(request, channel: str = "", page: int = 1, limit: int = 50):
    return success(list_deal_maps(channel=channel, page=page, limit=limit))


@router.post("/groupon/deal-map", response=dict, summary="新增/更新团购套餐商品映射")
def deal_map_upsert(request, data: DealMapSchema):
    result = upsert_deal_map(
        channel=data.channel,
        deal_id=data.deal_id,
        goods_id=data.goods_id,
        quantity=data.quantity or 1,
        deal_title=data.deal_title or "",
        remark=data.remark or "",
        is_active=True if data.is_active is None else bool(data.is_active),
    )
    return success(result, "保存成功")


@router.put("/groupon/deal-map/{map_id}", response=dict, summary="更新团购套餐商品映射")
def deal_map_update(request, map_id: str, data: DealMapSchema):
    result = upsert_deal_map(
        map_id=map_id,
        channel=data.channel,
        deal_id=data.deal_id,
        goods_id=data.goods_id,
        quantity=data.quantity or 1,
        deal_title=data.deal_title or "",
        remark=data.remark or "",
        is_active=True if data.is_active is None else bool(data.is_active),
    )
    return success(result, "更新成功")


@router.delete("/groupon/deal-map/{map_id}", response=dict, summary="删除团购套餐商品映射")
def deal_map_delete(request, map_id: str):
    delete_deal_map(map_id=map_id)
    return success(None, "已删除")
