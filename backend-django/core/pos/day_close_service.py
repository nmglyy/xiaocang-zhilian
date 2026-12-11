# -*- coding: utf-8 -*-
"""POS 日结服务"""
from __future__ import annotations

from datetime import date, datetime, time
from decimal import Decimal
from typing import Optional

from django.db import transaction
from django.db.models import Count, Sum
from django.utils import timezone

from common.business_exceptions import raise_business_error
from common.error_codes import ErrorCode
from core.erp.money_utils import to_money
from core.pos.pos_model import PosCheckoutRecord, PosOrder, PosPayment, PosRefund

CASH_LIKE_METHODS = frozenset({"cash", "creditCard", "card"})


def _today() -> date:
    now = timezone.now()
    if timezone.is_aware(now):
        try:
            return timezone.localdate()
        except ValueError:
            return now.date()
    return now.date()


def _day_range(biz_date: date):
    start = datetime.combine(biz_date, time.min)
    end = datetime.combine(biz_date, time.max)
    now = timezone.now()
    if timezone.is_aware(now):
        try:
            start = timezone.make_aware(start)
            end = timezone.make_aware(end)
        except Exception:
            pass
    return start, end


def _to_decimal(value) -> Decimal:
    if value in (None, ""):
        return Decimal("0")
    return Decimal(str(value))


def _is_cash_like(method: str) -> bool:
    return (method or "cash") in CASH_LIKE_METHODS


def allocate_refund_across_payments(order: PosOrder, refund_amount: Decimal) -> list[dict]:
    """
    Split a refund across original successful payment lines by paid weight.
    Returns [{payment_method, amount, payment_id}, ...] excluding zero lines.
    """
    refund_amount = _to_decimal(refund_amount)
    if refund_amount <= 0:
        return []

    payments = list(
        order.payments.filter(
            is_deleted=False,
            payment_status__in=("success", "completed", "refunded"),
        ).order_by("payment_time", "sys_create_datetime")
    )
    if not payments:
        meta_pay = ""
        try:
            from core.pos.pos_service import _order_meta

            meta_pay = (_order_meta(order).get("pay_type") or "cash")
        except Exception:
            meta_pay = "cash"
        return [{"payment_method": meta_pay or "cash", "amount": refund_amount, "payment_id": None}]

    weights = []
    total_paid = Decimal("0")
    for payment in payments:
        amt = _to_decimal(payment.payment_amount)
        if amt <= 0:
            continue
        weights.append(payment)
        total_paid += amt

    if total_paid <= 0:
        return [{"payment_method": "cash", "amount": refund_amount, "payment_id": None}]

    allocations = []
    allocated = Decimal("0")
    for index, payment in enumerate(weights):
        if index == len(weights) - 1:
            share = refund_amount - allocated
        else:
            share = (refund_amount * _to_decimal(payment.payment_amount) / total_paid).quantize(Decimal("0.01"))
            allocated += share
        if share <= 0:
            continue
        allocations.append(
            {
                "payment_method": payment.payment_method or "cash",
                "amount": share,
                "payment_id": str(payment.id),
            }
        )
    return allocations


def _refund_cash_portion_for_day(*, cashier_id: str, start, end) -> tuple[Decimal, Decimal, list[dict]]:
    """Return (cash_refund_total, all_refund_total, by_method rows) for day's refunds."""
    refunds = (
        PosRefund.objects.filter(
            is_deleted=False,
            refund_time__gte=start,
            refund_time__lte=end,
            pos_order__cashier_id=cashier_id,
        )
        .select_related("pos_order")
        .prefetch_related("pos_order__payments")
    )
    by_method: dict[str, Decimal] = {}
    all_total = Decimal("0")
    cash_total = Decimal("0")
    for refund in refunds:
        amount = _to_decimal(refund.refund_amount)
        all_total += amount
        for line in allocate_refund_across_payments(refund.pos_order, amount):
            method = line["payment_method"] or "cash"
            by_method[method] = by_method.get(method, Decimal("0")) + _to_decimal(line["amount"])
            if _is_cash_like(method):
                cash_total += _to_decimal(line["amount"])
            # member_balance / wechat / alipay do not reduce drawer cash
    rows = [
        {"payment_method": method, "amount": float(to_money(amt)), "count": 0}
        for method, amt in sorted(by_method.items())
    ]
    return to_money(cash_total), to_money(all_total), rows


def preview_day_close(*, cashier_id: str, biz_date: Optional[date] = None) -> dict:
    biz_date = biz_date or _today()
    start, end = _day_range(biz_date)

    orders = PosOrder.objects.filter(
        is_deleted=False,
        cashier_id=cashier_id,
        order_status__in=("completed", "paid"),
        order_date__gte=start,
        order_date__lte=end,
    )
    order_stats = orders.aggregate(
        total_orders=Count("id"),
        total_revenue=Sum("total_amount"),
    )

    payments = PosPayment.objects.filter(
        is_deleted=False,
        payment_status__in=("completed", "success", "refunded"),
        payment_time__gte=start,
        payment_time__lte=end,
        pos_order__cashier_id=cashier_id,
    )
    cash_revenue = payments.filter(payment_method__in=list(CASH_LIKE_METHODS)).aggregate(s=Sum("payment_amount"))["s"] or 0
    non_cash_revenue = payments.exclude(payment_method__in=list(CASH_LIKE_METHODS)).aggregate(s=Sum("payment_amount"))["s"] or 0

    by_method = list(
        payments.values("payment_method")
        .annotate(amount=Sum("payment_amount"), count=Count("id"))
        .order_by("payment_method")
    )

    refund_stats = PosRefund.objects.filter(
        is_deleted=False,
        refund_time__gte=start,
        refund_time__lte=end,
        pos_order__cashier_id=cashier_id,
    ).aggregate(count=Count("id"))
    cash_refund, refund_total, refund_by_method = _refund_cash_portion_for_day(
        cashier_id=cashier_id, start=start, end=end
    )

    open_shift = (
        PosCheckoutRecord.objects.filter(
            cashier_id=cashier_id,
            end_time__isnull=True,
            is_deleted=False,
        )
        .order_by("-start_time")
        .first()
    )

    total_revenue = to_money(order_stats["total_revenue"] or 0)
    cash_amt = to_money(cash_revenue)
    non_cash_amt = to_money(non_cash_revenue)
    opening = to_money(open_shift.opening_cash) if open_shift else to_money(0)
    # Only cash-like refunds reduce drawer expected cash.
    expected_cash = opening + cash_amt - cash_refund

    return {
        "biz_date": biz_date.isoformat(),
        "cashier_id": cashier_id,
        "shift_id": str(open_shift.id) if open_shift else None,
        "shift_started_at": open_shift.start_time.isoformat() if open_shift else None,
        "opening_cash": float(opening),
        "total_orders": order_stats["total_orders"] or 0,
        "total_revenue": float(total_revenue),
        "cash_revenue": float(cash_amt),
        "non_cash_revenue": float(non_cash_amt),
        "refund_amount": float(refund_total),
        "refund_cash_amount": float(cash_refund),
        "refund_count": refund_stats["count"] or 0,
        "expected_cash": float(expected_cash),
        "by_method": [
            {
                "payment_method": row["payment_method"],
                "amount": float(to_money(row["amount"] or 0)),
                "count": row["count"] or 0,
            }
            for row in by_method
        ],
        "refund_by_method": refund_by_method,
    }


@transaction.atomic
def open_day_shift(*, cashier, opening_cash=0, remark: str = "", force: bool = False) -> PosCheckoutRecord:
    existing = PosCheckoutRecord.objects.filter(
        cashier=cashier,
        end_time__isnull=True,
        is_deleted=False,
    ).first()
    if existing:
        if not force:
            raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, "当前已有未日结班次，请先结账")
        # Force-close previous open shift so cashier can reopen.
        try:
            preview = preview_day_close(cashier_id=str(cashier.id))
            existing.closing_cash = to_money(preview.get("expected_cash") or existing.opening_cash or 0)
            existing.expected_cash = to_money(preview.get("expected_cash") or 0)
            existing.total_revenue = to_money(preview.get("total_revenue") or 0)
            existing.total_orders = int(preview.get("total_orders") or 0)
            existing.cash_revenue = to_money(preview.get("cash_revenue") or 0)
            existing.non_cash_revenue = to_money(preview.get("non_cash_revenue") or 0)
        except Exception:
            existing.closing_cash = existing.opening_cash or 0
            existing.expected_cash = existing.opening_cash or 0
        existing.end_time = timezone.now()
        force_note = "强制开班自动关班"
        existing.remark = f"{existing.remark}；{force_note}".strip("；") if existing.remark else force_note
        existing.save()

    return PosCheckoutRecord.objects.create(
        cashier=cashier,
        start_time=timezone.now(),
        opening_cash=to_money(opening_cash),
        closing_cash=0,
        total_revenue=0,
        total_orders=0,
        cash_revenue=0,
        non_cash_revenue=0,
        remark=remark or None,
        sys_creator=cashier,
    )


@transaction.atomic
def close_day_shift(
    *,
    cashier,
    closing_cash,
    remark: str = "",
    biz_date: Optional[date] = None,
) -> dict:
    shift = (
        PosCheckoutRecord.objects.filter(
            cashier=cashier,
            end_time__isnull=True,
            is_deleted=False,
        )
        .order_by("-start_time")
        .first()
    )
    if not shift:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, "没有进行中的班次，请先开班")

    preview = preview_day_close(cashier_id=str(cashier.id), biz_date=biz_date)
    closing = to_money(closing_cash)
    expected = to_money(preview["expected_cash"])
    cash_diff = closing - expected

    shift.end_time = timezone.now()
    shift.closing_cash = closing
    shift.expected_cash = expected
    shift.total_revenue = to_money(preview["total_revenue"])
    shift.total_orders = preview["total_orders"]
    shift.cash_revenue = to_money(preview["cash_revenue"])
    shift.non_cash_revenue = to_money(preview["non_cash_revenue"])
    note = remark or ""
    diff_note = f"长短款 {cash_diff}"
    shift.remark = f"{note}；{diff_note}".strip("；") if note else diff_note
    shift.save()

    return {
        "shift_id": str(shift.id),
        "opening_cash": float(to_money(shift.opening_cash)),
        "closing_cash": float(closing),
        "expected_cash": float(expected),
        "cash_diff": float(cash_diff),
        "refund_amount": preview.get("refund_amount", 0),
        "refund_cash_amount": preview.get("refund_cash_amount", 0),
        "refund_by_method": preview.get("refund_by_method") or [],
        "total_orders": shift.total_orders,
        "total_revenue": float(to_money(shift.total_revenue)),
        "cash_revenue": float(to_money(shift.cash_revenue)),
        "non_cash_revenue": float(to_money(shift.non_cash_revenue)),
        "closed_at": shift.end_time.isoformat(),
        "remark": shift.remark,
    }
