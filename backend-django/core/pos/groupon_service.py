# -*- coding: utf-8 -*-
"""团购核销业务：验券准备 / 确认核销 / 流水查询 / 套餐商品映射（美团 + 抖音）。"""
from __future__ import annotations

import uuid
from decimal import Decimal
from typing import Optional

from django.db import transaction
from django.utils import timezone

from common.business_exceptions import raise_business_error
from common.error_codes import ErrorCode
from core.erp.goods_model import Goods
from core.erp.money_utils import to_money
from core.pos.douyin_groupon_channel import (
    douyin_enabled,
    douyin_sandbox_enabled,
    get_douyin_client,
)
from core.pos.meituan_groupon_channel import get_meituan_client, meituan_enabled, meituan_sandbox_enabled
from core.pos.pos_model import PosGrouponDealMap, PosGrouponWriteOff


def serialize_writeoff(row: PosGrouponWriteOff) -> dict:
    return {
        "id": str(row.id),
        "channel": row.channel,
        "status": row.status,
        "coupon_code": row.coupon_code,
        "deal_id": row.deal_id or "",
        "deal_title": row.deal_title or "",
        "deal_value": float(row.deal_value or 0),
        "buy_price": float(row.buy_price or 0),
        "consume_num": int(row.consume_num or 1),
        "idempotent": row.idempotent or "",
        "poi_id": row.poi_id or "",
        "sandbox": bool(row.sandbox),
        "remark": row.remark or "",
        "goods_id": str(row.goods_id) if row.goods_id else "",
        "goods_name": row.goods_name or "",
        "goods_qty": float(row.goods_qty or 0),
        "mapped": bool(row.goods_id),
        "pos_order_id": str(row.pos_order_id) if row.pos_order_id else "",
        "pos_order_number": row.pos_order.number if row.pos_order_id and getattr(row, "pos_order", None) else "",
        "stock_synced": bool(row.stock_synced),
        "operator_id": str(row.operator_id) if row.operator_id else "",
        "verified_at": row.verified_at.strftime("%Y-%m-%d %H:%M:%S") if row.verified_at else "",
        "created_at": row.sys_create_datetime.strftime("%Y-%m-%d %H:%M:%S") if row.sys_create_datetime else "",
    }


def serialize_deal_map(row: PosGrouponDealMap) -> dict:
    goods = row.goods
    return {
        "id": str(row.id),
        "channel": row.channel,
        "deal_id": row.deal_id,
        "deal_title": row.deal_title or "",
        "goods_id": str(row.goods_id) if row.goods_id else "",
        "goods_name": goods.name if goods else "",
        "goods_number": goods.number if goods else "",
        "quantity": float(row.quantity or 1),
        "is_active": bool(row.is_active),
        "remark": row.remark or "",
        "created_at": row.sys_create_datetime.strftime("%Y-%m-%d %H:%M:%S") if row.sys_create_datetime else "",
    }


def channel_status() -> dict:
    return {
        "meituan": {
            "enabled": meituan_enabled(),
            "sandbox": meituan_sandbox_enabled(),
            "label": "美团团购",
        },
        "douyin": {
            "enabled": douyin_enabled(),
            "sandbox": douyin_sandbox_enabled(),
            "label": "抖音团购",
        },
        "internal": {
            "enabled": True,
            "sandbox": False,
            "label": "系统订单",
        },
    }


def resolve_deal_goods(*, channel: str, deal_id: str) -> Optional[PosGrouponDealMap]:
    deal_id = str(deal_id or "").strip()
    if not deal_id:
        return None
    return (
        PosGrouponDealMap.objects.select_related("goods")
        .filter(channel=channel, deal_id=deal_id, is_active=True, is_deleted=False)
        .first()
    )


def _apply_goods_mapping(row: PosGrouponWriteOff, *, channel: str, deal_id: str, consume_num: int = 1) -> dict:
    """按映射表回写商品；返回给前端的 mapping 摘要。"""
    mapping = resolve_deal_goods(channel=channel, deal_id=deal_id)
    if not mapping:
        row.goods = None
        row.goods_name = None
        row.goods_qty = Decimal("0")
        return {"mapped": False, "goods_id": "", "goods_name": "", "goods_qty": 0, "hint": "未配置套餐商品映射"}
    qty = Decimal(str(mapping.quantity or 1)) * Decimal(str(max(int(consume_num or 1), 1)))
    row.goods = mapping.goods
    row.goods_name = (mapping.goods.name if mapping.goods else "")[:128] or None
    row.goods_qty = qty
    return {
        "mapped": True,
        "goods_id": str(mapping.goods_id),
        "goods_name": mapping.goods.name if mapping.goods else "",
        "goods_number": mapping.goods.number if mapping.goods else "",
        "goods_qty": float(qty),
        "hint": "",
    }


def _create_prepared_row(*, channel: str, code: str, prepared: dict, operator=None) -> tuple:
    raw = prepared.get("raw") or prepared
    if isinstance(raw, dict):
        raw = {
            **raw,
            "encrypted_code": prepared.get("encrypted_code") or raw.get("encrypted_code"),
            "verify_token": prepared.get("verify_token") or raw.get("verify_token"),
            "order_id": prepared.get("order_id") or raw.get("order_id"),
        }
    row = PosGrouponWriteOff(
        channel=channel,
        status="prepared",
        coupon_code=str(prepared.get("coupon_code") or code).strip()[:64],
        deal_id=str(prepared.get("deal_id") or "")[:64] or None,
        deal_title=(prepared.get("deal_title") or "")[:256] or None,
        deal_value=to_money(prepared.get("deal_value") or 0),
        buy_price=to_money(prepared.get("buy_price") or 0),
        consume_num=1,
        poi_id=str(prepared.get("poi_id") or "")[:64] or None,
        sandbox=bool(prepared.get("sandbox")),
        operator=operator,
        raw_prepare=raw if isinstance(raw, dict) else {"raw": raw},
        idempotent=str(prepared.get("verify_token") or "")[:64] or None,
    )
    mapping_info = _apply_goods_mapping(row, channel=channel, deal_id=row.deal_id or "")
    row.save()
    return row, mapping_info


def _mark_failed(row: PosGrouponWriteOff, exc: Exception, *, idempotent: str, operator=None):
    row.status = "failed"
    row.remark = str(exc)[:500]
    row.idempotent = idempotent
    if operator is not None:
        row.operator = operator
    row.save()


def _assert_can_sell(row: PosGrouponWriteOff, *, num: int = 1, operator=None) -> None:
    """平台验券前校验：已映射商品 + 有仓库 + 库存够（服务类跳过库存）。"""
    from core.erp.goods_model import Inventory
    from core.erp.outbound_service import expand_outbound_requirements, get_goods_type
    from core.pos.pos_service import PosOrderService

    deal_id = row.deal_id or ""
    mapping = resolve_deal_goods(channel=row.channel, deal_id=deal_id)
    if not mapping and not row.goods_id:
        raise_business_error(
            ErrorCode.COMMON_VALIDATION_ERROR,
            "未配置套餐商品映射，无法按销售出库；请先在「门店POS → 团购映射」绑定商品",
        )
    goods = mapping.goods if mapping else Goods.objects.filter(id=row.goods_id).first()
    if not goods:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, "映射商品不存在")

    per = Decimal(str((mapping.quantity if mapping else row.goods_qty) or 1))
    qty = per * Decimal(str(max(int(num or 1), 1)))

    operator_id = str(operator.id) if operator is not None else (str(row.operator_id) if row.operator_id else None)
    try:
        store = PosOrderService.resolve_store(
            user_id=operator_id, store_id=str(row.store_id) if row.store_id else None
        )
    except Exception:
        store = None
    warehouse_id = (
        (str(store.warehouse_id) if store and store.warehouse_id else None)
        or PosOrderService._default_warehouse_id(user_id=operator_id, store_id=str(store.id) if store else None)
    )
    if not warehouse_id:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, "未配置门店仓库，无法销售出库")

    if get_goods_type(goods) == Goods.GoodsType.SERVICE:
        return

    requirements = expand_outbound_requirements(goods, qty)
    for mat, need_qty, _batch in requirements:
        inv = Inventory.objects.filter(
            warehouse_id=warehouse_id, goods_id=mat.id, is_deleted=False
        ).first()
        have = Decimal(str(inv.total_quantity or 0)) if inv else Decimal("0")
        if have < need_qty:
            raise_business_error(
                ErrorCode.COMMON_VALIDATION_ERROR,
                f"商品 {mat.name} 库存不足（需要 {need_qty}，当前 {have}）",
            )


def _fulfill_as_sale(row: PosGrouponWriteOff, *, operator=None) -> dict:
    """核销成功 = 团购券支付的一笔零售销售：建 POS 订单 + 销售出库扣库存。"""
    from core.pos.pos_model import PosOrder, PosOrderItem, PosPayment, PosSystemConfig
    from core.pos.pos_service import PosOrderService, _order_meta, _save_order_meta

    if row.pos_order_id and row.stock_synced:
        order = row.pos_order
        return {
            "order_id": str(order.id),
            "order_number": order.number,
            "stock_synced": True,
            "hint": "已出库",
        }

    if not row.goods_id:
        raise_business_error(
            ErrorCode.COMMON_VALIDATION_ERROR,
            "未配置套餐商品映射，无法按销售出库；请先在「门店POS → 团购映射」绑定商品",
        )

    goods = Goods.objects.filter(id=row.goods_id, is_deleted=False).first()
    if not goods:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, "映射商品不存在或已删除")

    qty = to_money(row.goods_qty or 1, "0.0001")
    if qty <= 0:
        qty = Decimal("1")

    # 顾客实付按购买价；门市价作原价，差价记优惠
    pay_amount = to_money(row.buy_price or 0)
    list_amount = to_money(row.deal_value or 0)
    if pay_amount <= 0:
        pay_amount = list_amount if list_amount > 0 else Decimal("0.01")
    if list_amount < pay_amount:
        list_amount = pay_amount
    unit_price = (list_amount / qty).quantize(Decimal("0.01")) if qty else list_amount
    line_total = (unit_price * qty).quantize(Decimal("0.01"))
    discount = max(line_total - pay_amount, Decimal("0"))

    operator_id = str(operator.id) if operator is not None else (str(row.operator_id) if row.operator_id else None)
    store = None
    try:
        store = PosOrderService.resolve_store(user_id=operator_id, store_id=str(row.store_id) if row.store_id else None)
    except Exception:
        store = None
    if store and not row.store_id:
        row.store = store

    warehouse_id = (
        (str(store.warehouse_id) if store and store.warehouse_id else None)
        or PosOrderService._default_warehouse_id(user_id=operator_id, store_id=str(store.id) if store else None)
    )
    if not warehouse_id:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, "未配置门店仓库，无法销售出库")

    walk_in = PosSystemConfig.ensure_walk_in_client()
    client_id = str(walk_in.id) if walk_in else None

    channel_label = {"meituan": "美团", "douyin": "抖音"}.get(row.channel, row.channel)
    order = PosOrder.objects.create(
        number=PosOrder.get_number(),
        order_type="groupon",
        order_status="pending_payment",
        client_id=client_id,
        cashier_id=operator_id,
        store_id=store.id if store else None,
        warehouse_id=warehouse_id,
        order_date=timezone.now(),
        total_amount=line_total,
        received_amount=Decimal("0"),
        discount_amount=discount,
        points_deducted=0,
        points_earned=0,
        remark=f"{channel_label}团购核销 {row.coupon_code} {row.deal_title or ''}".strip()[:500],
    )
    PosOrderItem.objects.create(
        pos_order=order,
        goods=goods,
        quantity=qty,
        unit_price=unit_price,
        total_amount=line_total,
        discount_rate=Decimal("0"),
        discount_amount=discount,
        remark=f"deal:{row.deal_id or ''}"[:200],
    )
    PosPayment.objects.create(
        pos_order=order,
        payment_method="groupon",
        payment_amount=pay_amount,
        transaction_id=row.idempotent or row.coupon_code,
        payment_status="success",
        payment_time=timezone.now(),
        remark=f"{channel_label}券核销",
    )
    _save_order_meta(
        order,
        source="groupon_writeoff",
        groupon_channel=row.channel,
        groupon_writeoff_id=str(row.id),
        groupon_coupon_code=row.coupon_code,
        pay_type="groupon",
        write_off=True,
        fulfilled=False,
    )

    try:
        order = PosOrderService._fulfill_paid_order(order)
    except Exception as exc:
        # 库存不足等：回滚由外层 atomic 处理；转业务错误
        msg = str(exc)
        if "库存不足" in msg or "ERP_STOCK" in msg or "batch" in msg.lower():
            raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, msg)
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, f"团购销售出库失败: {msg}")

    row.pos_order = order
    meta = _order_meta(order)
    row.stock_synced = bool(meta.get("stock_synced") or order.order_status == "completed")
    row.save(update_fields=["pos_order", "store", "stock_synced", "sys_update_datetime"])

    return {
        "order_id": str(order.id),
        "order_number": order.number,
        "stock_synced": row.stock_synced,
        "warehouse_id": str(warehouse_id),
        "pay_amount": float(pay_amount),
        "hint": "已按团购券销售出库" if row.stock_synced else "订单已创建",
    }


def _finalize_success(
    row: PosGrouponWriteOff,
    *,
    code: str,
    num: int,
    consumed: dict,
    idempotent: str,
    remark: str = "",
    operator=None,
) -> dict:
    row.status = "success"
    row.coupon_code = str(consumed.get("coupon_code") or code).strip()[:64]
    row.deal_id = str(consumed.get("deal_id") or row.deal_id or "")[:64] or None
    row.deal_title = (consumed.get("deal_title") or row.deal_title or "")[:256] or None
    row.deal_value = to_money(consumed.get("deal_value") or row.deal_value or 0)
    row.buy_price = to_money(consumed.get("buy_price") or row.buy_price or 0)
    row.consume_num = int(consumed.get("consumed_num") or num)
    row.idempotent = idempotent
    row.poi_id = str(consumed.get("poi_id") or row.poi_id or "")[:64] or None
    row.sandbox = bool(consumed.get("sandbox"))
    row.raw_consume = consumed.get("raw") or consumed
    row.remark = (remark or consumed.get("message") or "")[:500] or None
    row.verified_at = timezone.now()
    if operator is not None:
        row.operator = operator
    mapping_info = _apply_goods_mapping(
        row, channel=row.channel, deal_id=row.deal_id or "", consume_num=row.consume_num
    )
    row.save()

    sale_info = _fulfill_as_sale(row, operator=operator)
    row.refresh_from_db()

    result = serialize_writeoff(row)
    result["consume"] = consumed
    result["mapping"] = mapping_info
    result["sale"] = sale_info
    return result


@transaction.atomic
def prepare_meituan_coupon(*, code: str, operator=None) -> dict:
    client = get_meituan_client()
    try:
        prepared = client.prepare(code)
    except ValueError as exc:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, str(exc))
    except RuntimeError as exc:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, str(exc))

    row, mapping_info = _create_prepared_row(
        channel="meituan", code=code, prepared=prepared, operator=operator
    )
    result = serialize_writeoff(row)
    result["prepare"] = prepared
    result["mapping"] = mapping_info
    return result


@transaction.atomic
def consume_meituan_coupon(
    *,
    code: str,
    num: int = 1,
    writeoff_id: str = "",
    remark: str = "",
    operator=None,
) -> dict:
    code = str(code or "").strip()
    if not code:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, "请输入/扫描美团券码")
    num = max(int(num or 1), 1)

    row = None
    if writeoff_id:
        row = PosGrouponWriteOff.objects.select_for_update().filter(id=writeoff_id, channel="meituan").first()
    if row is None:
        row = (
            PosGrouponWriteOff.objects.select_for_update()
            .filter(channel="meituan", coupon_code=code, status="prepared")
            .order_by("-sys_create_datetime")
            .first()
        )
    if row and row.status == "success":
        return serialize_writeoff(row)

    idempotent = (row.idempotent if row and row.idempotent else None) or f"POS{uuid.uuid4().hex}"
    if row is None:
        row = PosGrouponWriteOff(
            channel="meituan",
            status="prepared",
            coupon_code=code,
            operator=operator,
        )

    if not (row.deal_id or row.goods_id):
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, "请先验券再确认核销")
    _assert_can_sell(row, num=num, operator=operator)

    client = get_meituan_client()
    try:
        consumed = client.consume(code, num=num, idempotent=idempotent)
    except (ValueError, RuntimeError) as exc:
        _mark_failed(row, exc, idempotent=idempotent, operator=operator)
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, str(exc))

    return _finalize_success(
        row, code=code, num=num, consumed=consumed, idempotent=idempotent, remark=remark, operator=operator
    )


@transaction.atomic
def prepare_douyin_coupon(*, code: str, operator=None) -> dict:
    client = get_douyin_client()
    try:
        prepared = client.prepare(code)
    except ValueError as exc:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, str(exc))
    except RuntimeError as exc:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, str(exc))

    row, mapping_info = _create_prepared_row(
        channel="douyin", code=code, prepared=prepared, operator=operator
    )
    result = serialize_writeoff(row)
    result["prepare"] = prepared
    result["mapping"] = mapping_info
    return result


@transaction.atomic
def consume_douyin_coupon(
    *,
    code: str,
    num: int = 1,
    writeoff_id: str = "",
    remark: str = "",
    operator=None,
) -> dict:
    code = str(code or "").strip()
    if not code:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, "请输入/扫描抖音券码")
    num = max(int(num or 1), 1)

    row = None
    if writeoff_id:
        row = PosGrouponWriteOff.objects.select_for_update().filter(id=writeoff_id, channel="douyin").first()
    if row is None:
        row = (
            PosGrouponWriteOff.objects.select_for_update()
            .filter(channel="douyin", coupon_code=code, status="prepared")
            .order_by("-sys_create_datetime")
            .first()
        )
    if row and row.status == "success":
        return serialize_writeoff(row)

    raw_prep = (row.raw_prepare if row else None) or {}
    if not isinstance(raw_prep, dict):
        raw_prep = {}
    encrypted_code = raw_prep.get("encrypted_code") or ""
    verify_token = (
        (row.idempotent if row and row.idempotent else None)
        or raw_prep.get("verify_token")
        or f"POS{uuid.uuid4().hex}"
    )
    idempotent = str(verify_token)[:64]

    if row is None:
        row = PosGrouponWriteOff(
            channel="douyin",
            status="prepared",
            coupon_code=code[:64],
            operator=operator,
        )

    if not (row.deal_id or row.goods_id):
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, "请先验券再确认核销")
    _assert_can_sell(row, num=num, operator=operator)

    client = get_douyin_client()
    try:
        consumed = client.consume(
            code,
            num=num,
            encrypted_codes=[encrypted_code] if encrypted_code else None,
            verify_token=idempotent,
            idempotent=idempotent,
        )
    except (ValueError, RuntimeError) as exc:
        _mark_failed(row, exc, idempotent=idempotent, operator=operator)
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, str(exc))

    return _finalize_success(
        row, code=code, num=num, consumed=consumed, idempotent=idempotent, remark=remark, operator=operator
    )


def prepare_groupon_coupon(*, channel: str, code: str, operator=None) -> dict:
    ch = (channel or "meituan").strip().lower()
    if ch == "meituan":
        return prepare_meituan_coupon(code=code, operator=operator)
    if ch == "douyin":
        return prepare_douyin_coupon(code=code, operator=operator)
    raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, "暂仅支持美团/抖音团购")


def consume_groupon_coupon(
    *,
    channel: str,
    code: str,
    num: int = 1,
    writeoff_id: str = "",
    remark: str = "",
    operator=None,
) -> dict:
    ch = (channel or "meituan").strip().lower()
    if ch == "meituan":
        return consume_meituan_coupon(
            code=code, num=num, writeoff_id=writeoff_id, remark=remark, operator=operator
        )
    if ch == "douyin":
        return consume_douyin_coupon(
            code=code, num=num, writeoff_id=writeoff_id, remark=remark, operator=operator
        )
    raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, "暂仅支持美团/抖音团购")


def list_groupon_writeoffs(*, channel: str = "", page: int = 1, limit: int = 20) -> dict:
    qs = PosGrouponWriteOff.objects.filter(is_deleted=False).order_by("-sys_create_datetime")
    if channel:
        qs = qs.filter(channel=channel)
    page = max(int(page or 1), 1)
    limit = min(max(int(limit or 20), 1), 100)
    total = qs.count()
    start = (page - 1) * limit
    rows = [serialize_writeoff(r) for r in qs[start : start + limit]]
    return {"list": rows, "count": total, "page": page, "limit": limit}


def list_deal_maps(*, channel: str = "", page: int = 1, limit: int = 50) -> dict:
    qs = (
        PosGrouponDealMap.objects.filter(is_deleted=False)
        .select_related("goods")
        .order_by("channel", "deal_id")
    )
    if channel:
        qs = qs.filter(channel=channel)
    page = max(int(page or 1), 1)
    limit = min(max(int(limit or 50), 1), 200)
    total = qs.count()
    start = (page - 1) * limit
    rows = [serialize_deal_map(r) for r in qs[start : start + limit]]
    return {"list": rows, "count": total, "page": page, "limit": limit}


@transaction.atomic
def upsert_deal_map(
    *,
    channel: str,
    deal_id: str,
    goods_id: str,
    quantity: float = 1,
    deal_title: str = "",
    remark: str = "",
    is_active: bool = True,
    map_id: str = "",
) -> dict:
    channel = (channel or "").strip().lower()
    deal_id = str(deal_id or "").strip()
    goods_id = str(goods_id or "").strip()
    if channel not in ("meituan", "douyin"):
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, "渠道仅支持 meituan / douyin")
    if not deal_id:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, "请填写平台套餐/SKU ID")
    if not goods_id:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, "请选择本系统商品")
    goods = Goods.objects.filter(id=goods_id, is_deleted=False).first()
    if not goods:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, "商品不存在")

    row = None
    if map_id:
        row = PosGrouponDealMap.objects.filter(id=map_id, is_deleted=False).first()
    if row is None:
        row = PosGrouponDealMap.objects.filter(channel=channel, deal_id=deal_id, is_deleted=False).first()
    if row is None:
        row = PosGrouponDealMap(channel=channel, deal_id=deal_id)

    row.channel = channel
    row.deal_id = deal_id[:64]
    row.deal_title = (deal_title or "")[:256] or None
    row.goods = goods
    row.quantity = Decimal(str(quantity or 1))
    row.is_active = bool(is_active)
    row.remark = (remark or "")[:256] or None
    row.is_deleted = False
    row.save()
    return serialize_deal_map(row)


def delete_deal_map(*, map_id: str) -> None:
    row = PosGrouponDealMap.objects.filter(id=map_id, is_deleted=False).first()
    if not row:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, "映射不存在")
    row.soft_delete()


@transaction.atomic
def bind_deal_goods_from_writeoff(
    *,
    channel: str,
    deal_id: str,
    goods_id: str,
    quantity: float = 1,
    deal_title: str = "",
    writeoff_id: str = "",
) -> dict:
    """收银台一键绑定：保存映射，并回写当前验券单的商品信息。"""
    mapping = upsert_deal_map(
        channel=channel,
        deal_id=deal_id,
        goods_id=goods_id,
        quantity=quantity,
        deal_title=deal_title or "",
        is_active=True,
    )
    mapping_info = {
        "mapped": True,
        "goods_id": mapping.get("goods_id") or "",
        "goods_name": mapping.get("goods_name") or "",
        "goods_number": mapping.get("goods_number") or "",
        "goods_qty": float(mapping.get("quantity") or 1),
        "hint": "",
    }
    if writeoff_id:
        row = PosGrouponWriteOff.objects.filter(id=writeoff_id, is_deleted=False).first()
        if row and row.status == "prepared":
            mapping_info = _apply_goods_mapping(
                row,
                channel=row.channel or channel,
                deal_id=row.deal_id or deal_id,
                consume_num=int(row.consume_num or 1),
            )
            row.save(update_fields=["goods", "goods_name", "goods_qty"])
    return {"mapping": mapping_info, "deal_map": mapping}
