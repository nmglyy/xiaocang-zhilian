#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""采购只读 Tools。返回 JSON 字符串，供 Agent / 离线模式使用。"""
from __future__ import annotations

import json
from datetime import timedelta
from decimal import Decimal
from typing import Any, Callable, Dict, List, Optional

from django.db.models import Avg, Count, Max, Min, Sum
from django.utils import timezone

from core.erp.purchase_model import PurchaseOrder, PurchaseOrderItem, PurchaseReturn
from core.workflow.ticket_models import TicketApprovalRecord, TicketCustomField, TicketRecord
from core.workflow.workflow_models import State, Workflow


def _json(data: Any) -> str:
    def default(obj):
        if isinstance(obj, Decimal):
            return float(obj)
        return str(obj)

    return json.dumps(data, ensure_ascii=False, default=default)


def _status_label(status: str) -> str:
    return dict(PurchaseOrder.STATUS_CHOICES).get(status, status or "")


def _resolve_order(order_id: str = "", number: str = "") -> Optional[PurchaseOrder]:
    qs = PurchaseOrder.objects.filter(is_deleted=False).select_related(
        "supplier", "warehouse", "dept"
    )
    order_id = (order_id or "").strip()
    number = (number or "").strip()
    if order_id:
        return qs.filter(id=order_id).first()
    if number:
        return qs.filter(number=number).first()
    return None


def _serialize_order(order: PurchaseOrder, include_items: bool = True) -> Dict[str, Any]:
    data: Dict[str, Any] = {
        "id": str(order.id),
        "number": order.number,
        "status": order.status,
        "status_label": _status_label(order.status),
        "supplier_id": str(order.supplier_id) if order.supplier_id else None,
        "supplier_name": getattr(order.supplier, "name", None),
        "warehouse_name": getattr(order.warehouse, "name", None),
        "dept_name": getattr(order.dept, "name", None),
        "handler": order.handler,
        "order_date": str(order.order_date) if order.order_date else None,
        "delivery_date": str(order.delivery_date) if order.delivery_date else None,
        "total_amount": order.total_amount,
        "paid_amount": order.paid_amount,
        "other_amount": order.other_amount,
        "remark": order.remark or "",
    }
    if include_items:
        items = []
        for item in order.items.filter(is_deleted=False).select_related("goods", "unit"):
            qty = item.quantity
            price = item.price
            items.append(
                {
                    "id": str(item.id),
                    "goods_id": str(item.goods_id) if item.goods_id else None,
                    "goods_name": getattr(item.goods, "name", None),
                    "specification": getattr(item.goods, "specification", None)
                    or getattr(item.goods, "spec", None),
                    "unit_name": getattr(item.unit, "name", None),
                    "quantity": qty,
                    "price": price,
                    "amount": item.total_amount,
                }
            )
        data["items"] = items
        data["item_count"] = len(items)
    return data


def _get_approval_summary(order_id: str) -> Dict[str, Any]:
    type_ids = TicketCustomField.objects.filter(
        field_key="business_type", text_value="purchase_order"
    ).values_list("ticket_id", flat=True)
    ticket_ids = TicketCustomField.objects.filter(
        field_key="business_id",
        text_value=str(order_id),
        ticket_id__in=type_ids,
    ).values_list("ticket_id", flat=True)
    ticket = (
        TicketRecord.objects.filter(id__in=ticket_ids)
        .order_by("-sys_create_datetime")
        .first()
    )
    if not ticket:
        return {"found": False, "message": "未找到该采购单的审批记录"}

    workflow = Workflow.objects.filter(id=ticket.workflow_id).only("id", "name").first()
    state = State.objects.filter(id=ticket.state_id).only("id", "name", "type_id").first()
    pending = list(
        TicketApprovalRecord.objects.filter(
            ticket=ticket,
            status=TicketApprovalRecord.APPROVAL_STATUS_PENDING,
        ).values("approver", "approver_name", "batch_no", "state_name")
    )
    history = list(
        TicketApprovalRecord.objects.filter(ticket=ticket)
        .exclude(status=TicketApprovalRecord.APPROVAL_STATUS_PENDING)
        .order_by("sys_create_datetime")
        .values(
            "approver",
            "approver_name",
            "status",
            "batch_no",
            "state_name",
            "comment",
            "sys_create_datetime",
        )[:20]
    )
    return {
        "found": True,
        "ticket_sn": ticket.sn,
        "title": ticket.title,
        "workflow_name": getattr(workflow, "name", None),
        "current_state": getattr(state, "name", None),
        "state_type_id": getattr(state, "type_id", None),
        "relation": ticket.relation,
        "pending_approvers": [
            {
                "approver": p.get("approver"),
                "name": p.get("approver_name") or p.get("approver"),
                "batch_no": p.get("batch_no"),
                "state_name": p.get("state_name"),
            }
            for p in pending
        ],
        "history": [
            {
                "approver": h.get("approver_name") or h.get("approver"),
                "status": h.get("status"),
                "batch_no": h.get("batch_no"),
                "state_name": h.get("state_name"),
                "comment": h.get("comment") or "",
                "time": str(h.get("sys_create_datetime") or ""),
            }
            for h in history
        ],
    }


def build_purchase_tool_fns(
    *,
    default_order_id: str = "",
    default_number: str = "",
) -> List[Callable]:
    """构造可被 Agno 直接挂载的 Python 函数列表。"""

    def get_purchase_order(order_id: str = "", number: str = "") -> str:
        """获取采购订单详情（含明细）。可传 order_id 或 number；都空则用当前上下文单据。"""
        oid = order_id or default_order_id
        num = number or (default_number if not order_id else "")
        order = _resolve_order(oid, num)
        if not order:
            return _json({"found": False, "message": "未找到采购订单"})
        return _json({"found": True, "order": _serialize_order(order)})

    def get_purchase_approval(order_id: str = "") -> str:
        """获取采购订单审批状态：当前节点、待审人、历史。"""
        oid = (order_id or default_order_id or "").strip()
        if not oid and default_number:
            order = _resolve_order("", default_number)
            oid = str(order.id) if order else ""
        if not oid:
            return _json({"found": False, "message": "缺少采购单 ID"})
        return _json(_get_approval_summary(oid))

    def get_goods_price_stats(goods_id: str, days: int = 30) -> str:
        """查询商品近 N 天采购单价统计（均价/最高/最低/笔数）。"""
        goods_id = (goods_id or "").strip()
        if not goods_id:
            return _json({"found": False, "message": "缺少 goods_id"})
        days = max(1, min(int(days or 30), 365))
        since = timezone.now().date() - timedelta(days=days)
        qs = PurchaseOrderItem.objects.filter(
            is_deleted=False,
            goods_id=goods_id,
            purchase_order__is_deleted=False,
            purchase_order__order_date__gte=since,
            purchase_order__status__in=["approved", "processing", "completed", "pending"],
        )
        agg = qs.aggregate(
            avg_price=Avg("price"),
            max_price=Max("price"),
            min_price=Min("price"),
            count=Count("id"),
        )
        return _json(
            {
                "found": True,
                "goods_id": goods_id,
                "days": days,
                "avg_price": agg.get("avg_price"),
                "max_price": agg.get("max_price"),
                "min_price": agg.get("min_price"),
                "sample_count": agg.get("count") or 0,
            }
        )

    def get_supplier_recent_stats(supplier_id: str = "", days: int = 90) -> str:
        """供应商近 N 天采购订单与退货摘要。"""
        sid = (supplier_id or "").strip()
        if not sid and default_order_id:
            order = _resolve_order(default_order_id, "")
            sid = str(order.supplier_id) if order else ""
        if not sid:
            return _json({"found": False, "message": "缺少 supplier_id"})
        days = max(1, min(int(days or 90), 365))
        since = timezone.now().date() - timedelta(days=days)
        orders = PurchaseOrder.objects.filter(
            is_deleted=False,
            supplier_id=sid,
            order_date__gte=since,
        )
        order_agg = orders.aggregate(count=Count("id"), amount=Sum("total_amount"))
        returns = PurchaseReturn.objects.filter(
            is_deleted=False,
            supplier_id=sid,
            sys_create_datetime__date__gte=since,
        )
        return_count = returns.count()
        return _json(
            {
                "found": True,
                "supplier_id": sid,
                "days": days,
                "order_count": order_agg.get("count") or 0,
                "order_amount": order_agg.get("amount") or 0,
                "return_count": return_count,
            }
        )

    def search_purchase_orders(keyword: str = "", status: str = "", limit: int = 10) -> str:
        """按单号/经手人关键词检索采购单，最多 20 条。"""
        limit = max(1, min(int(limit or 10), 20))
        qs = PurchaseOrder.objects.filter(is_deleted=False).select_related("supplier", "dept")
        keyword = (keyword or "").strip()
        status = (status or "").strip()
        if keyword:
            qs = qs.filter(models_q_number_or_handler(keyword))
        if status:
            qs = qs.filter(status=status)
        rows = []
        for order in qs.order_by("-order_date", "-sys_create_datetime")[:limit]:
            rows.append(
                {
                    "id": str(order.id),
                    "number": order.number,
                    "status": order.status,
                    "status_label": _status_label(order.status),
                    "supplier_name": getattr(order.supplier, "name", None),
                    "total_amount": order.total_amount,
                    "handler": order.handler,
                    "order_date": str(order.order_date) if order.order_date else None,
                }
            )
        return _json({"found": True, "count": len(rows), "orders": rows})

    return [
        get_purchase_order,
        get_purchase_approval,
        get_goods_price_stats,
        get_supplier_recent_stats,
        search_purchase_orders,
    ]


def models_q_number_or_handler(keyword: str):
    from django.db.models import Q

    return Q(number__icontains=keyword) | Q(handler__icontains=keyword)


def run_offline_purchase_analysis(
    *,
    question: str,
    default_order_id: str = "",
    default_number: str = "",
) -> Dict[str, Any]:
    """
    无大模型密钥时的离线分析：直接调工具拼装中文结论，保证功能可演示。
    """
    tools = {fn.__name__: fn for fn in build_purchase_tool_fns(
        default_order_id=default_order_id,
        default_number=default_number,
    )}
    traces: List[Dict[str, Any]] = []
    risks: List[Dict[str, str]] = []

    order_raw = tools["get_purchase_order"]()
    traces.append({"name": "get_purchase_order", "ok": True})
    order_payload = json.loads(order_raw)
    if not order_payload.get("found"):
        return {
            "content": "未找到关联的采购订单，请先在采购单详情中打开助手，或提供单号。",
            "structured": {"summary": "未找到单据", "risks": [], "refs": []},
            "tool_traces": traces,
            "mode": "offline",
        }

    order = order_payload["order"]
    approval_raw = tools["get_purchase_approval"](order["id"])
    traces.append({"name": "get_purchase_approval", "ok": True})
    approval = json.loads(approval_raw)

    supplier_raw = tools["get_supplier_recent_stats"](order.get("supplier_id") or "")
    traces.append({"name": "get_supplier_recent_stats", "ok": True})
    supplier = json.loads(supplier_raw)

    # 价差异常（逐行）
    price_notes = []
    for item in order.get("items") or []:
        gid = item.get("goods_id")
        if not gid:
            continue
        stats_raw = tools["get_goods_price_stats"](gid, 30)
        traces.append({"name": "get_goods_price_stats", "ok": True, "goods_id": gid})
        stats = json.loads(stats_raw)
        avg = stats.get("avg_price")
        price = item.get("price")
        if avg and price and float(avg) > 0:
            ratio = float(price) / float(avg)
            if ratio >= 1.2:
                price_notes.append(
                    f"{item.get('goods_name')}: 本单单价 {price}，近30天均价 {round(float(avg), 2)}（高 {round((ratio-1)*100, 1)}%）"
                )
                risks.append(
                    {
                        "level": "high" if ratio >= 1.5 else "medium",
                        "title": "采购单价偏高",
                        "detail": price_notes[-1],
                    }
                )

    if order.get("status") == "pending":
        pending_names = [p.get("name") for p in (approval.get("pending_approvers") or []) if p.get("name")]
        if approval.get("found") and pending_names:
            risks.append(
                {
                    "level": "medium",
                    "title": "审批中",
                    "detail": f"当前节点「{approval.get('current_state')}」，待审人：{'、'.join(pending_names)}",
                }
            )
        elif not approval.get("found"):
            risks.append(
                {
                    "level": "high",
                    "title": "状态异常",
                    "detail": "单据状态为待审核，但未找到审批流记录",
                }
            )

    if order.get("status") == "draft":
        risks.append({"level": "low", "title": "草稿未提交", "detail": "单据仍为草稿，尚未进入审批"})

    lines = [
        f"### 结论",
        f"采购单 **{order.get('number')}** 当前状态：**{order.get('status_label')}**，"
        f"供应商 **{order.get('supplier_name') or '-'}**，金额 **{order.get('total_amount')}**。",
        "",
        "### 审批",
    ]
    if approval.get("found"):
        pending_names = [p.get("name") for p in (approval.get("pending_approvers") or []) if p.get("name")]
        lines.append(
            f"- 流程：{approval.get('workflow_name') or '-'} / 节点：{approval.get('current_state') or '-'}"
        )
        lines.append(f"- 待审人：{'、'.join(pending_names) if pending_names else '无（可能已结束或自动跳过）'}")
    else:
        lines.append(f"- {approval.get('message')}")

    lines.extend(["", "### 供应商近况"])
    if supplier.get("found"):
        lines.append(
            f"- 近 {supplier.get('days')} 天订单 {supplier.get('order_count')} 笔，"
            f"金额 {supplier.get('order_amount')}，退货 {supplier.get('return_count')} 笔"
        )
    else:
        lines.append("- 暂无供应商统计")

    if price_notes:
        lines.extend(["", "### 价格对比"])
        lines.extend([f"- {n}" for n in price_notes])

    if risks:
        lines.extend(["", "### 风险点"])
        for r in risks:
            lines.append(f"- [{r['level']}] {r['title']}：{r['detail']}")
    else:
        lines.extend(["", "### 风险点", "- 未发现明显异常（基于当前只读数据）"])

    lines.extend(["", f"> 离线模式回复（未配置大模型密钥）。问题：{question[:80]}"])

    return {
        "content": "\n".join(lines),
        "structured": {
            "summary": f"{order.get('number')} {order.get('status_label')}",
            "risks": risks,
            "refs": [{"type": "purchase_order", "id": order.get("id"), "number": order.get("number")}],
        },
        "tool_traces": traces,
        "mode": "offline",
    }
