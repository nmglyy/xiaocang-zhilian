#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""CRM 报价单：创建/状态流转/转销售订单。"""
from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any, Optional

from django.db import transaction
from django.db.models import Prefetch, Q, QuerySet
from django.utils import timezone
from ninja.errors import HttpError

from core.crm.crm_model import CrmOpportunity, CrmQuote, CrmQuoteLine
from core.erp.base_model import Client, Warehouse
from core.erp.goods_model import Goods, GoodsUnit
from core.erp.money_utils import calc_line_amounts, to_decimal, to_money
from core.erp.sales_model import SalesOrder, SalesOrderItem

EDITABLE_STATUSES = {"draft"}
SENDABLE_STATUSES = {"draft"}
ACCEPTABLE_STATUSES = {"draft", "sent"}
REJECTABLE_STATUSES = {"draft", "sent"}
# S114 审计#17：draft 是内部草稿、客户从未见过，不该能转销售单；
# sent（已发出未确认）与 accepted（客户已接受）才允许转单。
CONVERTIBLE_STATUSES = {"accepted", "sent"}


def _expire_if_needed(quote: CrmQuote) -> CrmQuote:
    if (
        quote.status in ("draft", "sent")
        and quote.valid_until
        and quote.valid_until < date.today()
    ):
        quote.status = "expired"
        quote.save(update_fields=["status", "sys_update_datetime"])
    return quote


def filter_quotes(qs: QuerySet, filters) -> QuerySet:
    keyword = getattr(filters, "keyword", None)
    if keyword:
        kw = keyword.strip()
        if kw:
            qs = qs.filter(
                Q(quote_no__icontains=kw)
                | Q(name__icontains=kw)
                | Q(client__name__icontains=kw)
                | Q(contact_name__icontains=kw)
            )
    return qs


def get_quote_detail(quote_id: str) -> CrmQuote:
    quote = (
        CrmQuote.objects.filter(id=quote_id, is_deleted=False)
        .select_related("client", "opportunity", "owner", "sales_order")
        .prefetch_related(
            Prefetch(
                "lines",
                queryset=CrmQuoteLine.objects.filter(is_deleted=False)
                .select_related("goods", "unit")
                .order_by("line_no", "sys_create_datetime"),
            )
        )
        .first()
    )
    if not quote:
        raise HttpError(404, "报价单不存在")
    return _expire_if_needed(quote)


def _normalize_lines(raw_lines: list) -> list[dict[str, Any]]:
    if not raw_lines:
        raise HttpError(400, "至少需要一行明细")
    lines: list[dict[str, Any]] = []
    for idx, item in enumerate(raw_lines, start=1):
        goods_id = getattr(item, "goods_id", None) or (item.get("goods_id") if isinstance(item, dict) else None)
        if not goods_id:
            raise HttpError(400, f"第 {idx} 行缺少商品")
        goods = Goods.objects.filter(id=goods_id, is_deleted=False).select_related("unit").first()
        if not goods:
            raise HttpError(404, f"第 {idx} 行商品不存在")
        unit_id = getattr(item, "unit_id", None) or (item.get("unit_id") if isinstance(item, dict) else None)
        unit_id = unit_id or (str(goods.unit_id) if goods.unit_id else None)
        if not unit_id:
            raise HttpError(400, f"第 {idx} 行缺少单位")
        unit = GoodsUnit.objects.filter(id=unit_id, is_deleted=False).first()
        if not unit:
            raise HttpError(404, f"第 {idx} 行单位不存在")

        quantity = to_decimal(
            getattr(item, "quantity", None)
            if not isinstance(item, dict)
            else item.get("quantity")
        )
        if quantity <= 0:
            raise HttpError(400, f"第 {idx} 行数量须大于 0")
        price = to_decimal(
            getattr(item, "price", None) if not isinstance(item, dict) else item.get("price"),
            default=str(goods.retail_price or 0),
        )
        discount_rate = to_decimal(
            getattr(item, "discount_rate", None)
            if not isinstance(item, dict)
            else item.get("discount_rate"),
            default="0",
        )
        tax_rate = to_decimal(
            getattr(item, "tax_rate", None) if not isinstance(item, dict) else item.get("tax_rate"),
            default="0",
        )
        discount_amount, tax_amount, total_amount = calc_line_amounts(
            price, quantity, discount_rate, tax_rate
        )
        goods_name = (
            getattr(item, "goods_name", None)
            if not isinstance(item, dict)
            else item.get("goods_name")
        ) or goods.name
        remark = getattr(item, "remark", None) if not isinstance(item, dict) else item.get("remark")
        lines.append(
            {
                "goods": goods,
                "unit": unit,
                "goods_name": str(goods_name)[:128],
                "quantity": quantity,
                "price": to_money(price),
                "discount_rate": discount_rate,
                "tax_rate": tax_rate,
                "discount_amount": discount_amount,
                "tax_amount": tax_amount,
                "total_amount": total_amount,
                "line_no": idx,
                "remark": (str(remark)[:256] if remark else None),
            }
        )
    return lines


def _replace_lines(quote: CrmQuote, lines: list[dict[str, Any]], creator_id=None) -> Decimal:
    CrmQuoteLine.objects.filter(quote_id=quote.id, is_deleted=False).update(is_deleted=True)
    total = Decimal("0")
    for row in lines:
        CrmQuoteLine.objects.create(
            quote=quote,
            goods=row["goods"],
            unit=row["unit"],
            goods_name=row["goods_name"],
            quantity=row["quantity"],
            price=row["price"],
            discount_rate=row["discount_rate"],
            tax_rate=row["tax_rate"],
            discount_amount=row["discount_amount"],
            tax_amount=row["tax_amount"],
            total_amount=row["total_amount"],
            line_no=row["line_no"],
            remark=row["remark"],
            sys_creator_id=creator_id,
        )
        total += row["total_amount"]
    return to_money(total)


@transaction.atomic
def create_quote(request, data) -> CrmQuote:
    client = Client.objects.filter(id=data.client_id, is_deleted=False).first()
    if not client:
        raise HttpError(404, "客户不存在")
    opportunity = None
    if data.opportunity_id:
        opportunity = CrmOpportunity.objects.filter(
            id=data.opportunity_id, is_deleted=False
        ).first()
        if not opportunity:
            raise HttpError(404, "商机不存在")
        if str(opportunity.client_id) != str(client.id):
            raise HttpError(400, "商机客户与报价客户不一致")

    lines = _normalize_lines(list(data.lines or []))
    owner_id = data.owner_id or getattr(request.auth, "id", None)
    quote = CrmQuote.objects.create(
        quote_no=CrmQuote.get_number(),
        name=(data.name or "").strip() or f"{client.name}-报价",
        client=client,
        opportunity=opportunity,
        owner_id=owner_id,
        status="draft",
        valid_until=data.valid_until,
        contact_name=data.contact_name or client.contact,
        contact_phone=data.contact_phone or client.phone,
        remark=data.remark,
        sys_creator_id=getattr(request.auth, "id", None),
    )
    quote.amount = _replace_lines(quote, lines, creator_id=getattr(request.auth, "id", None))
    quote.save(update_fields=["amount", "sys_update_datetime"])
    if opportunity and (not opportunity.amount or opportunity.amount == 0):
        opportunity.amount = quote.amount
        opportunity.save(update_fields=["amount", "sys_update_datetime"])
    return get_quote_detail(str(quote.id))


@transaction.atomic
def update_quote(request, quote: CrmQuote, data) -> CrmQuote:
    quote = _expire_if_needed(quote)
    if quote.status not in EDITABLE_STATUSES:
        raise HttpError(400, "仅草稿报价可编辑")
    if str(data.client_id) != str(quote.client_id):
        raise HttpError(400, "不可更换报价客户")

    opportunity = quote.opportunity
    if data.opportunity_id:
        opportunity = CrmOpportunity.objects.filter(
            id=data.opportunity_id, is_deleted=False
        ).first()
        if not opportunity:
            raise HttpError(404, "商机不存在")
        if str(opportunity.client_id) != str(quote.client_id):
            raise HttpError(400, "商机客户与报价客户不一致")

    lines = _normalize_lines(list(data.lines or []))
    quote.name = (data.name or "").strip() or quote.name
    quote.opportunity = opportunity
    if data.owner_id:
        quote.owner_id = data.owner_id
    quote.valid_until = data.valid_until
    quote.contact_name = data.contact_name
    quote.contact_phone = data.contact_phone
    quote.remark = data.remark
    quote.sys_modifier_id = getattr(request.auth, "id", None)
    quote.amount = _replace_lines(quote, lines, creator_id=getattr(request.auth, "id", None))
    quote.save()
    return get_quote_detail(str(quote.id))


@transaction.atomic
def send_quote(quote: CrmQuote) -> CrmQuote:
    quote = _expire_if_needed(quote)
    if quote.status == "expired":
        raise HttpError(400, "报价已过期")
    if quote.status not in SENDABLE_STATUSES:
        raise HttpError(400, "仅草稿可发出")
    if not quote.lines.filter(is_deleted=False).exists():
        raise HttpError(400, "无明细无法发出")
    quote.status = "sent"
    quote.sent_at = timezone.now()
    quote.save(update_fields=["status", "sent_at", "sys_update_datetime"])
    return get_quote_detail(str(quote.id))


@transaction.atomic
def accept_quote(quote: CrmQuote) -> CrmQuote:
    quote = _expire_if_needed(quote)
    if quote.status == "expired":
        raise HttpError(400, "报价已过期")
    if quote.status == "accepted":
        return get_quote_detail(str(quote.id))
    if quote.status not in ACCEPTABLE_STATUSES:
        raise HttpError(400, "当前状态不可接受")
    quote.status = "accepted"
    quote.accepted_at = timezone.now()
    quote.save(update_fields=["status", "accepted_at", "sys_update_datetime"])
    if quote.opportunity_id and quote.opportunity and quote.opportunity.status == "open":
        quote.opportunity.amount = quote.amount
        quote.opportunity.save(update_fields=["amount", "sys_update_datetime"])
    return get_quote_detail(str(quote.id))


@transaction.atomic
def reject_quote(quote: CrmQuote, reason: Optional[str] = None) -> CrmQuote:
    quote = _expire_if_needed(quote)
    if quote.status not in REJECTABLE_STATUSES:
        raise HttpError(400, "当前状态不可拒绝")
    quote.status = "rejected"
    if reason:
        quote.remark = ((quote.remark or "") + f"\n拒绝原因: {reason}").strip()[:512]
    quote.save(update_fields=["status", "remark", "sys_update_datetime"])
    return get_quote_detail(str(quote.id))


@transaction.atomic
def cancel_quote(quote: CrmQuote) -> CrmQuote:
    if quote.sales_order_id:
        raise HttpError(400, "已转销售单，不可作废")
    if quote.status in ("cancelled", "expired"):
        return get_quote_detail(str(quote.id))
    quote.status = "cancelled"
    quote.save(update_fields=["status", "sys_update_datetime"])
    return get_quote_detail(str(quote.id))


@transaction.atomic
def convert_quote_to_sales_order(request, quote: CrmQuote, warehouse_id: str) -> dict[str, Any]:
    """接受（或草稿/已发出自动接受）后生成草稿销售单。"""
    quote = _expire_if_needed(quote)
    if quote.status == "expired":
        raise HttpError(400, "报价已过期，无法转单")
    if quote.sales_order_id:
        raise HttpError(400, "已转过销售单")
    if quote.status not in CONVERTIBLE_STATUSES:
        raise HttpError(400, "当前状态不可转销售单")

    warehouse = Warehouse.objects.filter(id=warehouse_id, is_deleted=False).first()
    if not warehouse:
        raise HttpError(404, "仓库不存在")

    lines = list(
        CrmQuoteLine.objects.filter(quote_id=quote.id, is_deleted=False)
        .select_related("goods", "unit")
        .order_by("line_no")
    )
    if not lines:
        raise HttpError(400, "无明细无法转单")

    # S114 审计#17：转单不再伪造 accepted——报价是否被客户接受是独立
    # 业务事实，只能由 accept_quote 产生；转单动作本身不改报价状态。
    # （原代码把 draft/sent 报价直接改写 status='accepted' + accepted_at=now，
    # 制造了从未发生的客户确认。）

    order = SalesOrder.objects.create(
        number=SalesOrder.get_number(),
        client_id=quote.client_id,
        warehouse_id=warehouse.id,
        contact=quote.contact_name or quote.client.contact,
        phone=quote.contact_phone or quote.client.phone,
        order_date=date.today(),
        total_amount=quote.amount or Decimal("0"),
        status="draft",
        remark=f"CRM报价转单 {quote.quote_no}: {quote.name}",
        sys_creator_id=getattr(request.auth, "id", None),
    )
    total = Decimal("0")
    for row in lines:
        item = SalesOrderItem(
            sales_order=order,
            goods_id=row.goods_id,
            unit_id=row.unit_id,
            quantity=row.quantity,
            price=row.price,
            discount_rate=row.discount_rate,
            tax_rate=row.tax_rate,
            remark=row.remark,
            sys_creator_id=getattr(request.auth, "id", None),
        )
        item.discount_amount, item.tax_amount, item.total_amount = calc_line_amounts(
            item.price, item.quantity, item.discount_rate, item.tax_rate
        )
        item.save()
        total += item.total_amount

    order.total_amount = to_money(total)
    order.save(update_fields=["total_amount", "sys_update_datetime"])

    quote.sales_order = order
    quote.save(update_fields=["sales_order", "sys_update_datetime"])

    if quote.opportunity_id:
        opp = quote.opportunity
        if opp and not opp.sales_order_id:
            opp.sales_order = order
            opp.amount = order.total_amount
            opp.save(update_fields=["sales_order", "amount", "sys_update_datetime"])

    return {
        "quote": get_quote_detail(str(quote.id)),
        "sales_order_id": str(order.id),
        "sales_order_number": order.number,
    }
