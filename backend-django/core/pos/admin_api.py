#!/usr/bin/env python
# -*- coding: utf-8 -*-

from typing import List, Optional
from datetime import date
from decimal import Decimal

from django.db.models import F
from django.shortcuts import get_object_or_404
from django.utils import timezone
from ninja import Query, Router, Schema
from ninja.pagination import paginate

from common.fu_crud import create, delete, retrieve, update
from common.fu_pagination import MyPagination
from common.fu_schema import response_success

from .admin_schema import (
    PosAdminCouponBatchIssueSchema,
    PosAdminCouponFilters,
    PosAdminCouponSchema,
    PosAdminCouponSchemaIn,
    PosAdminCouponUpdateSchema,
    PosAdminOrderFilters,
    PosAdminOrderSchema,
    PosAdminPaymentFilters,
    PosAdminPaymentSchema,
    PosAdminRefundFilters,
    PosAdminRefundSchema,
)
from .day_close_service import close_day_shift, open_day_shift, preview_day_close
from .pos_constants import COUPON_TYPE_CHOICES
from .pos_model import PosCheckoutRecord, PosCoupon, PosOrder, PosPayment, PosRefund

router = Router()

COUPON_TYPES = {item[0] for item in COUPON_TYPE_CHOICES}


def _coupon_queryset():
    return PosCoupon.objects.filter(is_deleted=False).select_related("client").order_by(
        "-sys_create_datetime"
    )


def _apply_coupon_status(queryset, status: Optional[str]):
    if not status:
        return queryset
    now = timezone.now()
    key = str(status).strip().lower()
    if key in {"valid", "available"}:
        return queryset.filter(
            is_active=True,
            start_date__lte=now,
            end_date__gte=now,
            usage_count__lt=F("max_usage"),
        )
    if key in {"used", "exhausted"}:
        return queryset.filter(usage_count__gte=F("max_usage"))
    if key == "expired":
        return queryset.filter(end_date__lt=now)
    if key in {"inactive", "disabled"}:
        return queryset.filter(is_active=False)
    return queryset


def _normalize_coupon_payload(payload: dict) -> dict:
    data = dict(payload or {})
    coupon_type = str(data.get("coupon_type") or "cash").strip().lower()
    if coupon_type not in COUPON_TYPES:
        raise ValueError("不支持的优惠券类型")
    start_date = data.get("start_date")
    end_date = data.get("end_date")
    if start_date and end_date and end_date < start_date:
        raise ValueError("结束时间不能早于开始时间")
    client_id = data.get("client_id")
    if client_id in ("", 0, "0"):
        client_id = None
    return {
        "name": str(data.get("name") or "").strip(),
        "coupon_type": coupon_type,
        "discount_value": Decimal(str(data.get("discount_value") or 0)),
        "min_amount": Decimal(str(data.get("min_amount") or 0)),
        "client_id": str(client_id) if client_id else None,
        "start_date": start_date,
        "end_date": end_date,
        "max_usage": max(int(data.get("max_usage") or 1), 1),
        "is_active": bool(data.get("is_active", True)),
    }


def _order_queryset():
    return (
        PosOrder.objects.filter(is_deleted=False)
        .select_related("client", "cashier", "store", "warehouse", "coupon")
        .prefetch_related("items__goods__unit", "payments", "refunds")
        .order_by("-order_date", "-sys_create_datetime")
    )


def _refund_queryset():
    return (
        PosRefund.objects.filter(is_deleted=False)
        .select_related("pos_order__client", "pos_order__cashier", "refunded_by")
        .prefetch_related("pos_order__items__goods__unit")
        .order_by("-refund_time", "-sys_create_datetime")
    )


def _payment_queryset():
    return (
        PosPayment.objects.filter(is_deleted=False)
        .select_related("pos_order__client", "pos_order__cashier")
        .order_by("-payment_time", "-sys_create_datetime")
    )


@router.get("/pos-order", response=List[PosAdminOrderSchema], summary="获取 POS 销售单列表")
@paginate(MyPagination)
def list_pos_order(request, filters: PosAdminOrderFilters = Query(...)):
    return retrieve(request, PosOrder, filters).filter(is_deleted=False).select_related(
        "client", "cashier", "store", "warehouse", "coupon"
    ).prefetch_related("items__goods__unit", "payments", "refunds").order_by(
        "-order_date", "-sys_create_datetime"
    )


@router.get("/pos-order/{order_id}", response=PosAdminOrderSchema, summary="获取 POS 销售单详情")
def get_pos_order(request, order_id: str):
    return get_object_or_404(_order_queryset(), id=order_id)


@router.get("/pos-refund", response=List[PosAdminRefundSchema], summary="获取 POS 退货单列表")
@paginate(MyPagination)
def list_pos_refund(request, filters: PosAdminRefundFilters = Query(...)):
    return retrieve(request, PosRefund, filters).filter(is_deleted=False).select_related(
        "pos_order__client", "pos_order__cashier", "refunded_by"
    ).prefetch_related("pos_order__items__goods__unit").order_by(
        "-refund_time", "-sys_create_datetime"
    )


@router.get("/pos-refund/{refund_id}", response=PosAdminRefundSchema, summary="获取 POS 退货单详情")
def get_pos_refund(request, refund_id: str):
    return get_object_or_404(_refund_queryset(), id=refund_id)


@router.get("/pos-payment", response=List[PosAdminPaymentSchema], summary="获取 POS 付款记录列表")
@paginate(MyPagination)
def list_pos_payment(request, filters: PosAdminPaymentFilters = Query(...)):
    return retrieve(request, PosPayment, filters).filter(is_deleted=False).select_related(
        "pos_order__client", "pos_order__cashier"
    ).order_by("-payment_time", "-sys_create_datetime")


@router.get("/pos-payment/{payment_id}", response=PosAdminPaymentSchema, summary="获取 POS 付款记录详情")
def get_pos_payment(request, payment_id: str):
    return get_object_or_404(_payment_queryset(), id=payment_id)


class DayCloseOpenSchema(Schema):
    opening_cash: float = 0
    remark: Optional[str] = None
    force: bool = False


class DayCloseCloseSchema(Schema):
    closing_cash: float
    remark: Optional[str] = None
    biz_date: Optional[date] = None


@router.get("/day-close/preview", summary="日结预览")
def api_day_close_preview(request, biz_date: Optional[date] = None, cashier_id: Optional[str] = None):
    user = request.auth
    target_cashier = cashier_id or str(getattr(user, "id", user))
    return preview_day_close(cashier_id=target_cashier, biz_date=biz_date)


@router.post("/day-close/open", summary="开班")
def api_day_close_open(request, data: DayCloseOpenSchema):
    shift = open_day_shift(
        cashier=request.auth,
        opening_cash=data.opening_cash,
        remark=data.remark or "",
        force=bool(data.force),
    )
    return {
        "shift_id": str(shift.id),
        "start_time": shift.start_time.isoformat() if shift.start_time else None,
        "opening_cash": float(shift.opening_cash or 0),
        "forced": bool(data.force),
    }


@router.post("/day-close/close", summary="日结关班")
def api_day_close_close(request, data: DayCloseCloseSchema):
    return close_day_shift(
        cashier=request.auth,
        closing_cash=data.closing_cash,
        remark=data.remark or "",
        biz_date=data.biz_date,
    )


@router.get("/day-close/records", summary="日结记录")
def api_day_close_records(request, limit: int = 30):
    qs = (
        PosCheckoutRecord.objects.filter(is_deleted=False)
        .select_related("cashier")
        .order_by("-start_time")[: max(1, min(limit, 100))]
    )
    rows = []
    for item in qs:
        if item.end_time:
            expected = float(item.expected_cash or 0)
            if expected == 0 and (item.opening_cash or item.cash_revenue):
                expected = float(item.opening_cash or 0) + float(item.cash_revenue or 0)
        else:
            preview = preview_day_close(cashier_id=str(item.cashier_id))
            expected = float(preview.get("expected_cash") or 0)
        closing = float(item.closing_cash or 0)
        rows.append(
            {
                "id": str(item.id),
                "cashier_id": str(item.cashier_id) if item.cashier_id else None,
                "cashier_name": item.cashier.name if item.cashier else None,
                "start_time": item.start_time.isoformat() if item.start_time else None,
                "end_time": item.end_time.isoformat() if item.end_time else None,
                "opening_cash": float(item.opening_cash or 0),
                "closing_cash": closing,
                "expected_cash": expected,
                "cash_diff": closing - expected if item.end_time else None,
                "total_orders": item.total_orders,
                "total_revenue": float(item.total_revenue or 0),
                "cash_revenue": float(item.cash_revenue or 0),
                "non_cash_revenue": float(item.non_cash_revenue or 0),
                "remark": item.remark,
                "status": "closed" if item.end_time else "open",
            }
        )
    return rows


@router.get("/pos-coupon", response=List[PosAdminCouponSchema], summary="优惠券列表")
@paginate(MyPagination)
def list_pos_coupon(
    request,
    filters: PosAdminCouponFilters = Query(...),
    status: Optional[str] = None,
):
    queryset = retrieve(request, PosCoupon, filters).filter(is_deleted=False).select_related("client")
    queryset = _apply_coupon_status(queryset, status)
    return queryset.order_by("-sys_create_datetime")


@router.post("/pos-coupon/batch-issue", summary="批量发券")
def batch_issue_pos_coupon(request, data: PosAdminCouponBatchIssueSchema):
    from ninja.errors import HttpError

    payload = data.model_dump() if hasattr(data, "model_dump") else data.dict()
    client_ids = [str(cid) for cid in (payload.get("client_ids") or []) if cid not in (None, "", 0, "0")]
    if not client_ids:
        raise HttpError(400, "请选择至少一个会员")
    try:
        base = _normalize_coupon_payload({**payload, "client_id": None})
    except ValueError as exc:
        raise HttpError(400, str(exc))
    if not base["name"]:
        raise HttpError(400, "请填写优惠券名称")

    created = []
    user_id = getattr(request.auth, "id", None)
    for client_id in client_ids:
        item = PosCoupon.objects.create(
            name=base["name"],
            coupon_type=base["coupon_type"],
            discount_value=base["discount_value"],
            min_amount=base["min_amount"],
            client_id=client_id,
            start_date=base["start_date"],
            end_date=base["end_date"],
            max_usage=base["max_usage"],
            is_active=base["is_active"],
            sys_creator_id=user_id,
        )
        created.append(str(item.id))
    return response_success("发券成功", {"count": len(created), "ids": created})


@router.get("/pos-coupon/{coupon_id}", response=PosAdminCouponSchema, summary="优惠券详情")
def get_pos_coupon(request, coupon_id: str):
    return get_object_or_404(_coupon_queryset(), id=coupon_id)


@router.post("/pos-coupon", response=PosAdminCouponSchema, summary="创建/发放优惠券")
def create_pos_coupon(request, data: PosAdminCouponSchemaIn):
    from ninja.errors import HttpError

    try:
        payload = _normalize_coupon_payload(data.model_dump() if hasattr(data, "model_dump") else data.dict())
    except ValueError as exc:
        raise HttpError(400, str(exc))
    if not payload["name"]:
        raise HttpError(400, "请填写优惠券名称")
    instance = create(request, payload, PosCoupon)
    return _coupon_queryset().get(id=instance.id)


@router.put("/pos-coupon/{coupon_id}", response=PosAdminCouponSchema, summary="更新优惠券")
def update_pos_coupon(request, coupon_id: str, data: PosAdminCouponUpdateSchema):
    from ninja.errors import HttpError

    raw = data.model_dump(exclude_none=True) if hasattr(data, "model_dump") else data.dict(exclude_none=True)
    try:
        current = get_object_or_404(_coupon_queryset(), id=coupon_id)
        merged = {
            "name": raw.get("name", current.name),
            "coupon_type": raw.get("coupon_type", current.coupon_type),
            "discount_value": raw.get("discount_value", float(current.discount_value or 0)),
            "min_amount": raw.get("min_amount", float(current.min_amount or 0)),
            "client_id": raw.get("client_id", str(current.client_id) if current.client_id else None),
            "start_date": raw.get("start_date", current.start_date),
            "end_date": raw.get("end_date", current.end_date),
            "max_usage": raw.get("max_usage", current.max_usage),
            "is_active": raw.get("is_active", current.is_active),
        }
        payload = _normalize_coupon_payload(merged)
    except ValueError as exc:
        raise HttpError(400, str(exc))
    update(request, coupon_id, payload, PosCoupon)
    return _coupon_queryset().get(id=coupon_id)


@router.delete("/pos-coupon/{coupon_id}", response=PosAdminCouponSchema, summary="删除优惠券")
def delete_pos_coupon(request, coupon_id: str):
    instance = delete(coupon_id, PosCoupon)
    return instance
