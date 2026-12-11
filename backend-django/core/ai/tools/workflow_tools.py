#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""审批辅助只读 Tools + 离线意见草稿。"""
from __future__ import annotations

import json
from decimal import Decimal
from typing import Any, Callable, Dict, List, Optional

from core.erp.goods_model import Inventory
from core.erp.purchase_model import PurchaseOrder
from core.workflow.ticket_models import TicketApprovalRecord, TicketCustomField, TicketRecord
from core.workflow.workflow_models import State, Workflow


def _json(data: Any) -> str:
    def default(obj):
        if isinstance(obj, Decimal):
            return float(obj)
        return str(obj)

    return json.dumps(data, ensure_ascii=False, default=default)


def _ticket_custom(ticket_id: str) -> Dict[str, str]:
    rows = TicketCustomField.objects.filter(ticket_id=ticket_id).values("field_key", "text_value")
    return {r["field_key"]: (r["text_value"] or "") for r in rows}


def _find_ticket(
    *,
    ticket_id: str = "",
    business_type: str = "",
    business_id: str = "",
) -> Optional[TicketRecord]:
    tid = (ticket_id or "").strip()
    if tid:
        return TicketRecord.objects.filter(id=tid).first()
    bt = (business_type or "").strip()
    bid = (business_id or "").strip()
    if not bt or not bid:
        return None
    type_ids = TicketCustomField.objects.filter(
        field_key="business_type", text_value=bt
    ).values_list("ticket_id", flat=True)
    ticket_ids = TicketCustomField.objects.filter(
        field_key="business_id",
        text_value=str(bid),
        ticket_id__in=type_ids,
    ).values_list("ticket_id", flat=True)
    return (
        TicketRecord.objects.filter(id__in=ticket_ids)
        .order_by("-sys_create_datetime")
        .first()
    )


def _serialize_ticket(ticket: TicketRecord) -> Dict[str, Any]:
    custom = _ticket_custom(str(ticket.id))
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
        "ticket_id": str(ticket.id),
        "ticket_sn": ticket.sn,
        "title": ticket.title,
        "workflow_name": getattr(workflow, "name", None),
        "current_state": getattr(state, "name", None),
        "state_type_id": getattr(state, "type_id", None),
        "relation": ticket.relation,
        "business_type": custom.get("business_type") or "",
        "business_id": custom.get("business_id") or "",
        "business_number": custom.get("business_number") or "",
        "business_status": custom.get("business_status") or "",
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


def build_approval_tool_fns(
    *,
    ticket_id: str = "",
    business_type: str = "",
    business_id: str = "",
    business_number: str = "",
) -> List[Callable]:
    default_ticket_id = (ticket_id or "").strip()
    default_bt = (business_type or "").strip()
    default_bid = (business_id or "").strip()
    default_number = (business_number or "").strip()

    def get_ticket_approval(
        ticket_id: str = "",
        business_type: str = "",
        business_id: str = "",
    ) -> str:
        """获取审批工单摘要：当前节点、待审人、业务关联、历史意见。"""
        ticket = _find_ticket(
            ticket_id=ticket_id or default_ticket_id,
            business_type=business_type or default_bt,
            business_id=business_id or default_bid,
        )
        if not ticket:
            return _json({"found": False, "message": "未找到审批工单"})
        return _json(_serialize_ticket(ticket))

    def get_purchase_context_for_approval(order_id: str = "", number: str = "") -> str:
        """审批场景下获取采购单摘要、价差与供应商近况（只读）。"""
        from core.ai.tools.purchase_tools import (
            build_purchase_tool_fns,
            run_offline_purchase_analysis,
        )

        oid = (order_id or default_bid if default_bt == "purchase_order" else "").strip()
        num = (number or default_number if default_bt == "purchase_order" else "").strip()
        if not oid and not num:
            return _json({"found": False, "message": "当前业务不是采购单或缺少单据 ID"})
        tools = {fn.__name__: fn for fn in build_purchase_tool_fns(default_order_id=oid, default_number=num)}
        order_raw = tools["get_purchase_order"](oid, num)
        order_payload = json.loads(order_raw)
        if not order_payload.get("found"):
            return order_raw
        offline = run_offline_purchase_analysis(question="审批风险", default_order_id=oid, default_number=num)
        return _json(
            {
                "found": True,
                "order": order_payload.get("order"),
                "risks": (offline.get("structured") or {}).get("risks") or [],
                "summary": (offline.get("structured") or {}).get("summary") or "",
            }
        )

    def get_goods_stock(goods_id: str = "", warehouse_id: str = "") -> str:
        """查询商品库存（可按仓库过滤）。"""
        gid = (goods_id or "").strip()
        if not gid:
            return _json({"found": False, "message": "缺少 goods_id"})
        qs = Inventory.objects.filter(goods_id=gid, is_deleted=False).select_related("warehouse", "goods")
        wid = (warehouse_id or "").strip()
        if wid:
            qs = qs.filter(warehouse_id=wid)
        rows = []
        total = Decimal("0")
        for inv in qs[:30]:
            qty = inv.total_quantity or Decimal("0")
            total += qty
            rows.append(
                {
                    "warehouse_id": str(inv.warehouse_id),
                    "warehouse_name": getattr(inv.warehouse, "name", None),
                    "goods_id": str(inv.goods_id),
                    "goods_name": getattr(inv.goods, "name", None),
                    "total_quantity": qty,
                    "has_stock": inv.has_stock,
                }
            )
        return _json(
            {
                "found": True,
                "goods_id": gid,
                "total_quantity": total,
                "warehouses": rows,
            }
        )

    def get_purchase_line_stocks(order_id: str = "") -> str:
        """汇总采购单明细对应的当前库存。"""
        oid = (order_id or (default_bid if default_bt == "purchase_order" else "")).strip()
        if not oid:
            return _json({"found": False, "message": "缺少采购单 ID"})
        order = (
            PurchaseOrder.objects.filter(id=oid, is_deleted=False)
            .select_related("warehouse")
            .first()
        )
        if not order:
            return _json({"found": False, "message": "采购单不存在"})
        warehouse_id = str(order.warehouse_id) if order.warehouse_id else ""
        lines = []
        for item in order.items.filter(is_deleted=False).select_related("goods")[:40]:
            gid = str(item.goods_id) if item.goods_id else ""
            stock_info = {"total_quantity": 0, "warehouses": []}
            if gid:
                stock_info = json.loads(get_goods_stock(gid, warehouse_id))
            lines.append(
                {
                    "goods_id": gid or None,
                    "goods_name": getattr(item.goods, "name", None),
                    "order_qty": item.quantity,
                    "price": item.price,
                    "stock_in_order_warehouse": stock_info.get("total_quantity") if stock_info.get("found") else None,
                    "stock_rows": stock_info.get("warehouses") if stock_info.get("found") else [],
                }
            )
        return _json(
            {
                "found": True,
                "order_id": str(order.id),
                "order_number": order.number,
                "warehouse_name": getattr(order.warehouse, "name", None),
                "lines": lines,
            }
        )

    return [
        get_ticket_approval,
        get_purchase_context_for_approval,
        get_goods_stock,
        get_purchase_line_stocks,
    ]


def run_offline_approval_analysis(
    *,
    question: str,
    ticket_id: str = "",
    business_type: str = "",
    business_id: str = "",
    business_number: str = "",
) -> Dict[str, Any]:
    tools = {
        fn.__name__: fn
        for fn in build_approval_tool_fns(
            ticket_id=ticket_id,
            business_type=business_type,
            business_id=business_id,
            business_number=business_number,
        )
    }
    traces: List[Dict[str, Any]] = []

    ticket_raw = tools["get_ticket_approval"]()
    traces.append({"name": "get_ticket_approval", "ok": True})
    ticket = json.loads(ticket_raw)
    if not ticket.get("found"):
        return {
            "content": ticket.get("message") or "未找到审批工单，请从待办审批打开助手。",
            "structured": {"summary": "未找到工单", "risks": [], "draft_approval": None},
            "tool_traces": traces,
            "mode": "offline",
        }

    bt = ticket.get("business_type") or business_type or ""
    bid = ticket.get("business_id") or business_id or ""
    number = ticket.get("business_number") or business_number or ""
    risks: List[Dict[str, str]] = []
    purchase_block = ""
    stock_notes: List[str] = []
    suggestion = "approve"
    high_risk = False

    if bt == "purchase_order" and (bid or number):
        purchase_raw = tools["get_purchase_context_for_approval"](bid, number)
        traces.append({"name": "get_purchase_context_for_approval", "ok": True})
        purchase = json.loads(purchase_raw)
        if purchase.get("found"):
            order = purchase.get("order") or {}
            for r in purchase.get("risks") or []:
                risks.append(r)
                if r.get("level") == "high":
                    high_risk = True
            purchase_block = (
                f"\n### 采购单据\n- 单号 {order.get('number')} / 状态 {order.get('status_label') or order.get('status')}\n"
                f"- 供应商 {order.get('supplier_name') or '-'} / 金额 {order.get('total_amount')}\n"
                f"- 仓库 {order.get('warehouse_name') or '-'} / 经办 {order.get('handler') or '-'}"
            )
            stock_raw = tools["get_purchase_line_stocks"](str(order.get("id") or bid))
            traces.append({"name": "get_purchase_line_stocks", "ok": True})
            stock = json.loads(stock_raw)
            if stock.get("found"):
                for line in (stock.get("lines") or [])[:8]:
                    sq = line.get("stock_in_order_warehouse")
                    oq = line.get("order_qty")
                    name = line.get("goods_name") or "-"
                    if sq is None:
                        continue
                    try:
                        if float(sq or 0) >= float(oq or 0) * 2 and float(oq or 0) > 0:
                            note = f"{name}: 本仓库存 {sq}，采购量 {oq}（库存偏高）"
                            stock_notes.append(note)
                            risks.append({"level": "medium", "title": "库存偏高", "detail": note})
                        elif float(sq or 0) <= 0 and float(oq or 0) > 0:
                            note = f"{name}: 本仓库存 {sq}，采购量 {oq}（缺货补货）"
                            stock_notes.append(note)
                    except (TypeError, ValueError):
                        continue

    pending = ticket.get("pending_approvers") or []
    pending_names = [p.get("name") for p in pending if p.get("name")]
    if not pending:
        risks.append(
            {
                "level": "low",
                "title": "无待审人",
                "detail": "当前工单没有待审批记录，可能已处理或非你的待办",
            }
        )

    if high_risk:
        suggestion = "review"
    elif any(r.get("level") == "medium" for r in risks):
        suggestion = "review"

    approve_comment = (
        f"同意。业务单 {number or bid or '-'}，节点「{ticket.get('current_state') or '-'}」。"
    )
    if stock_notes and not high_risk:
        approve_comment += " 已核对库存与金额，未见阻断性风险。"
    elif not risks:
        approve_comment += " 未见明显异常，建议通过。"

    reject_comment = "建议驳回：请补充说明。"
    if high_risk:
        titles = "；".join(r.get("detail") or r.get("title") or "" for r in risks if r.get("level") == "high")
        reject_comment = f"建议驳回：存在高风险点。{titles}"
    elif risks:
        reject_comment = f"建议驳回或退回修改：{risks[0].get('detail') or risks[0].get('title')}"

    draft = {
        "suggestion": suggestion,  # approve | reject | review
        "approve_comment": approve_comment[:500],
        "reject_comment": reject_comment[:500],
        "ticket_id": ticket.get("ticket_id"),
        "business_type": bt,
        "business_id": bid,
        "business_number": number,
    }

    lines = [
        "### 结论",
        f"工单 **{ticket.get('ticket_sn') or ticket.get('ticket_id')}**「{ticket.get('title') or '-'}」，"
        f"当前节点 **{ticket.get('current_state') or '-'}**。",
        f"业务：{bt or '-'} / {number or bid or '-'}",
        f"建议倾向：**{'通过' if suggestion == 'approve' else ('驳回' if suggestion == 'reject' else '再核对后决策')}**",
        "",
        "### 审批现状",
        f"- 流程：{ticket.get('workflow_name') or '-'}",
        f"- 待审人：{'、'.join(pending_names) if pending_names else '无'}",
    ]
    if purchase_block:
        lines.append(purchase_block)
    if stock_notes:
        lines.extend(["", "### 库存提示"])
        for n in stock_notes[:6]:
            lines.append(f"- {n}")
    if risks:
        lines.extend(["", "### 风险点"])
        for r in risks[:8]:
            lines.append(f"- [{r.get('level')}] {r.get('title')}：{r.get('detail')}")
    lines.extend(
        [
            "",
            "### 意见草稿（需你确认后才会真正审批）",
            f"- 通过意见：{draft['approve_comment']}",
            f"- 驳回意见：{draft['reject_comment']}",
            "",
            f"> 离线模式。问题：{(question or '')[:80]}",
            "> 助手不会自动通过或驳回，请使用下方按钮填入意见后自行确认。",
        ]
    )

    return {
        "content": "\n".join(lines),
        "structured": {
            "summary": f"{ticket.get('title') or number or '审批'} · {suggestion}",
            "risks": risks,
            "draft_approval": draft,
            "refs": [
                {"type": "ticket", "id": ticket.get("ticket_id"), "number": ticket.get("ticket_sn")},
                {"type": bt or "business", "id": bid, "number": number},
            ],
        },
        "tool_traces": traces,
        "mode": "offline",
    }
