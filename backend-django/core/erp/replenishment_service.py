# -*- coding: utf-8 -*-
"""补货决策：建议量 − 采购在途 = 净缺口；临期批次联动停补；一键转采购。"""
from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal
from typing import Any, Dict, List, Optional

from django.db import transaction
from django.db.models import Sum
from django.db.models.functions import Coalesce

from core.erp.goods_model import Batch, Goods
from core.erp.inventory_health_alert_service import InventoryHealthAlertService
from core.erp.inventory_health_service import InventoryHealthService, _d
from core.erp.money_utils import calc_line_amounts, to_decimal
from core.erp.purchase_model import PurchaseInItem, PurchaseOrder, PurchaseOrderItem
from core.erp.scope_utils import apply_owner_defaults

ZERO = Decimal("0")
# 草稿/待审也占在途，避免一键转采购后清单仍显示缺口、重复下单
OPEN_PO_STATUSES = ("draft", "pending", "approved", "processing")
RECEIVED_STATUSES = ("approved", "completed")


class ReplenishmentService:
    """补货清单（含在途净缺口 + 临期停补）。"""

    @classmethod
    def _today(cls):
        return InventoryHealthService._today()

    @classmethod
    def purchase_in_transit(
        cls,
        warehouse_id: Optional[str] = None,
        goods_ids: Optional[List[str]] = None,
    ) -> Dict[str, Decimal]:
        """
        按 goods_id（可选叠加 warehouse）汇总采购在途 =
        草稿/待审/已审/处理中订单订购量 − 已入库量。
        key: goods_id 或 f"{warehouse_id}:{goods_id}"
        """
        ordered_qs = PurchaseOrderItem.objects.filter(
            is_deleted=False,
            purchase_order__is_deleted=False,
            purchase_order__status__in=OPEN_PO_STATUSES,
        )
        received_qs = PurchaseInItem.objects.filter(
            is_deleted=False,
            purchase_in__is_deleted=False,
            purchase_in__status__in=RECEIVED_STATUSES,
            purchase_in__purchase_order__is_deleted=False,
            purchase_in__purchase_order__status__in=OPEN_PO_STATUSES,
        )
        if warehouse_id:
            ordered_qs = ordered_qs.filter(purchase_order__warehouse_id=warehouse_id)
            received_qs = received_qs.filter(purchase_in__warehouse_id=warehouse_id)
        if goods_ids:
            ordered_qs = ordered_qs.filter(goods_id__in=goods_ids)
            received_qs = received_qs.filter(goods_id__in=goods_ids)

        ordered_map: Dict[str, Decimal] = defaultdict(lambda: ZERO)
        for row in ordered_qs.values("goods_id", "purchase_order__warehouse_id").annotate(
            qty=Coalesce(Sum("quantity"), ZERO)
        ):
            gid = str(row["goods_id"])
            wid = str(row["purchase_order__warehouse_id"]) if row["purchase_order__warehouse_id"] else ""
            key = f"{wid}:{gid}" if warehouse_id or wid else gid
            # 始终用 warehouse+goods，便于与仓级库存对齐；全仓汇总时再折叠
            ordered_map[f"{wid}:{gid}"] += _d(row["qty"])

        received_map: Dict[str, Decimal] = defaultdict(lambda: ZERO)
        for row in received_qs.values("goods_id", "purchase_in__warehouse_id").annotate(
            qty=Coalesce(Sum("quantity"), ZERO)
        ):
            gid = str(row["goods_id"])
            wid = str(row["purchase_in__warehouse_id"]) if row["purchase_in__warehouse_id"] else ""
            received_map[f"{wid}:{gid}"] += _d(row["qty"])

        result: Dict[str, Decimal] = {}
        keys = set(ordered_map) | set(received_map)
        for key in keys:
            rem = max(ordered_map.get(key, ZERO) - received_map.get(key, ZERO), ZERO)
            if rem <= 0:
                continue
            if warehouse_id:
                # key already wid:gid
                result[key.split(":", 1)[-1]] = result.get(key.split(":", 1)[-1], ZERO) + rem
                result[key] = rem
            else:
                gid = key.split(":", 1)[-1]
                result[gid] = result.get(gid, ZERO) + rem
                result[key] = rem
        return result

    @classmethod
    def near_expiry_qty_by_goods(
        cls,
        warehouse_id: Optional[str] = None,
        within_days: int = 60,
        goods_ids: Optional[List[str]] = None,
    ) -> Dict[str, Decimal]:
        """剩余效期 ≤ within_days 的批次剩余数量，按 goods_id 汇总。"""
        today = cls._today()
        cutoff = today + timedelta(days=within_days)
        qs = Batch.objects.filter(
            is_deleted=False,
            has_stock=True,
            remain_quantity__gt=0,
            expiration_date__isnull=False,
            expiration_date__lte=cutoff,
        )
        if warehouse_id:
            qs = qs.filter(warehouse_id=warehouse_id)
        if goods_ids:
            qs = qs.filter(goods_id__in=goods_ids)
        out: Dict[str, Decimal] = defaultdict(lambda: ZERO)
        for row in qs.values("goods_id").annotate(qty=Coalesce(Sum("remain_quantity"), ZERO)):
            out[str(row["goods_id"])] += _d(row["qty"])
        return out

    @classmethod
    def resolve_rop_params(
        cls,
        goods_id: str,
        warehouse_id: Optional[str],
        rules: Dict[str, Any],
        goods_lead: int = 0,
        goods_safety: int = 0,
        goods_default_supplier_id: Optional[str] = None,
        supplier_lead_map: Optional[Dict[str, int]] = None,
    ) -> Dict[str, Any]:
        """
        轻量 ROP：
        cover_days = lead + safety
        ROP = 日均 × cover_days
        建议净缺口 = ROP − 库存 − 在途
        """
        default_lead = max(1, int(rules.get("default_lead_time_days") or 7))
        default_safety = max(0, int(rules.get("default_safety_days") or 7))
        lead = int(goods_lead or 0)
        safety = int(goods_safety or 0)
        supplier_id = None
        if lead <= 0:
            # 提前期回退：商品默认供应商 → 最近 PO 供应商
            supplier_id = cls.resolve_supplier(
                goods_id,
                warehouse_id,
                goods_default_supplier_id=goods_default_supplier_id,
            )
            if supplier_id and supplier_lead_map:
                lead = int(supplier_lead_map.get(supplier_id) or 0)
        if lead <= 0:
            lead = default_lead
        if safety <= 0:
            safety = default_safety
        cover_days = lead + safety
        return {
            "lead_time_days": lead,
            "safety_days": safety,
            "cover_days": cover_days,
            "supplier_id": supplier_id,
        }

    @classmethod
    def replenishment_list(
        cls,
        days: int = 30,
        warehouse_id: Optional[str] = None,
        category_id: Optional[str] = None,
        pause_near_expiry_days: int = 60,
        near_expiry_stock_ratio: float = 0.3,
        limit: int = 100,
    ) -> Dict[str, Any]:
        """
        补货清单（轻量 ROP）：
        ROP = 日均 × (提前期 + 安全天数)；净缺口 = ROP − 库存 − 在途；临期停补。
        """
        rules = InventoryHealthAlertService.get_rules()
        period_days = days or rules["days"]
        target_dos = float(rules["target_dos"])
        default_lead = int(rules.get("default_lead_time_days") or 7)
        default_safety = int(rules.get("default_safety_days") or 7)

        warehouse_ids: List[Optional[str]]
        if warehouse_id:
            warehouse_ids = [warehouse_id]
        else:
            from core.erp.goods_model import Inventory

            warehouse_ids = list(
                Inventory.objects.filter(is_deleted=False, total_quantity__gt=0)
                .values_list("warehouse_id", flat=True)
                .distinct()
            ) or [None]

        # 供应商提前期缓存
        from core.erp.base_model import Supplier

        supplier_lead_map = {
            str(r["id"]): int(r["lead_time_days"] or 0)
            for r in Supplier.objects.filter(is_deleted=False).values("id", "lead_time_days")
        }

        items: List[Dict[str, Any]] = []
        for wid in warehouse_ids:
            wid_s = str(wid) if wid else None
            rows = InventoryHealthService._sku_rows(
                days=period_days,
                warehouse_id=wid_s,
                category_id=category_id,
                stale_days=rules["stale_days"],
            )
            if not rows:
                continue
            gids = [r["goods_id"] for r in rows]
            goods_params = {
                str(g["id"]): g
                for g in Goods.objects.filter(id__in=gids, is_deleted=False).values(
                    "id", "lead_time_days", "safety_days", "default_supplier_id"
                )
            }
            in_transit = cls.purchase_in_transit(warehouse_id=wid_s, goods_ids=gids)
            near_map = cls.near_expiry_qty_by_goods(
                warehouse_id=wid_s, within_days=pause_near_expiry_days, goods_ids=gids
            )

            for row in rows:
                if not row.get("is_moving"):
                    continue

                sold_qty = float(row.get("sold_qty") or 0)
                stock_qty = float(row.get("stock_qty") or 0)
                daily = sold_qty / max(1, period_days)
                if daily <= 0:
                    continue

                gid = row["goods_id"]
                gp = goods_params.get(gid) or {}
                rop_p = cls.resolve_rop_params(
                    gid,
                    wid_s,
                    rules,
                    goods_lead=int(gp.get("lead_time_days") or 0),
                    goods_safety=int(gp.get("safety_days") or 0),
                    goods_default_supplier_id=(
                        str(gp["default_supplier_id"])
                        if gp.get("default_supplier_id")
                        else None
                    ),
                    supplier_lead_map=supplier_lead_map,
                )
                cover_days = int(rop_p["cover_days"])
                rop = daily * cover_days

                transit = float(in_transit.get(gid, ZERO) or 0)
                if wid_s:
                    transit = float(
                        in_transit.get(f"{wid_s}:{gid}", in_transit.get(gid, ZERO)) or 0
                    )
                available = stock_qty + transit
                # 可售天数按库存+在途
                available_dos = round(available / daily, 1) if daily > 0 else None
                # 低于 ROP 才进清单（等价于净缺口>0）
                net_gap = max(0.0, rop - available)
                suggest = max(0.0, rop - stock_qty)  # 毛建议（未扣在途）
                if net_gap <= 0 and (available_dos is None or available_dos > cover_days):
                    continue

                near_qty = float(near_map.get(gid, ZERO) or 0)
                stock = max(stock_qty, 0.0001)
                near_ratio = near_qty / stock
                pause = near_ratio >= near_expiry_stock_ratio and near_qty > 0

                dos = row.get("dos")
                reason = [
                    f"ROP={round(rop, 2)}",
                    f"覆盖{cover_days}天(L{rop_p['lead_time_days']}+S{rop_p['safety_days']})",
                ]
                if dos is not None:
                    reason.append(f"DOS={dos}")
                if transit > 0:
                    reason.append(f"在途{round(transit, 2)}")
                if pause:
                    reason.append(f"临期占比{round(near_ratio * 100, 1)}%停补")

                items.append(
                    {
                        "goods_id": gid,
                        "goods_number": row.get("goods_number"),
                        "goods_name": row.get("goods_name"),
                        "category_name": row.get("category_name"),
                        "warehouse_id": row.get("warehouse_id") or wid_s,
                        "warehouse_name": row.get("warehouse_name"),
                        "stock_qty": row.get("stock_qty"),
                        "sold_qty": row.get("sold_qty"),
                        "daily_qty": round(daily, 4),
                        "dos": dos,
                        "available_dos": available_dos,
                        "target_dos": target_dos,
                        "lead_time_days": rop_p["lead_time_days"],
                        "safety_days": rop_p["safety_days"],
                        "cover_days": cover_days,
                        "rop": round(rop, 4),
                        "suggest_qty": round(suggest, 4),
                        "in_transit_qty": round(transit, 4),
                        "net_gap": round(net_gap, 4),
                        "near_expiry_qty": round(near_qty, 4),
                        "pause_replenish": pause,
                        "need_purchase": (not pause) and net_gap > 0,
                        "reason_tags": reason,
                        "jump": {
                            "path": "/erp/purchase/order",
                            "query": {
                                "goods_id": gid,
                                "warehouse_id": str(row.get("warehouse_id") or wid_s or ""),
                                "suggest_qty": str(round(net_gap if not pause else 0, 4)),
                            },
                            "label": "去采购" if (not pause and net_gap > 0) else "查看",
                        },
                    }
                )

        # 需采购的按净缺口降序；停补的排后面
        items.sort(
            key=lambda x: (
                0 if x["need_purchase"] else 1,
                0 if not x["pause_replenish"] else 1,
                -x["net_gap"],
            )
        )
        limited = items[: max(1, min(int(limit), 200))]
        return {
            "days": period_days,
            "target_dos": target_dos,
            "default_lead_time_days": default_lead,
            "default_safety_days": default_safety,
            "pause_near_expiry_days": pause_near_expiry_days,
            "total": len(items),
            "need_purchase_count": sum(1 for i in items if i["need_purchase"]),
            "paused_count": sum(1 for i in items if i["pause_replenish"]),
            "covered_by_transit_count": sum(
                1 for i in items if (not i["pause_replenish"]) and i["net_gap"] <= 0
            ),
            "items": limited,
        }

    @classmethod
    def resolve_last_supplier(
        cls, goods_id: str, warehouse_id: Optional[str] = None
    ) -> Optional[str]:
        """取该商品最近一次非取消采购单的供应商；优先同仓。"""
        qs = PurchaseOrderItem.objects.filter(
            goods_id=goods_id,
            is_deleted=False,
            purchase_order__is_deleted=False,
        ).exclude(purchase_order__status="cancelled")
        if warehouse_id:
            sid = (
                qs.filter(purchase_order__warehouse_id=warehouse_id)
                .order_by(
                    "-purchase_order__order_date",
                    "-sys_create_datetime",
                )
                .values_list("purchase_order__supplier_id", flat=True)
                .first()
            )
            if sid:
                return str(sid)
        sid = (
            qs.order_by("-purchase_order__order_date", "-sys_create_datetime")
            .values_list("purchase_order__supplier_id", flat=True)
            .first()
        )
        return str(sid) if sid else None

    @classmethod
    def resolve_supplier(
        cls,
        goods_id: str,
        warehouse_id: Optional[str] = None,
        explicit_supplier_id: Optional[str] = None,
        goods_default_supplier_id: Optional[str] = None,
    ) -> Optional[str]:
        """
        供应商优先级：行指定 → 商品默认供应商 → 最近采购历史。
        """
        if explicit_supplier_id:
            return str(explicit_supplier_id)
        if goods_default_supplier_id:
            return str(goods_default_supplier_id)
        return cls.resolve_last_supplier(goods_id, warehouse_id)

    @classmethod
    def to_purchase_orders(
        cls,
        items: List[Dict[str, Any]],
        user=None,
        default_supplier_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        按 (warehouse, supplier) 分组生成草稿采购单。
        行字段：goods_id, warehouse_id, qty, supplier_id?(可选)
        无供应商且无法从历史推断 → skipped。
        """
        if not items:
            return {"created": [], "skipped": []}

        prepared: List[Dict[str, Any]] = []
        skipped: List[Dict[str, Any]] = []
        reserved: Dict[str, Decimal] = defaultdict(lambda: ZERO)

        goods_ids = list({str(i.get("goods_id")) for i in items if i.get("goods_id")})
        goods_map = {
            str(g.id): g
            for g in Goods.objects.filter(id__in=goods_ids, is_deleted=False).only(
                "id",
                "number",
                "name",
                "unit_id",
                "purchase_price",
                "can_purchase",
                "default_supplier_id",
            )
        }

        for raw in items:
            gid = str(raw.get("goods_id") or "")
            wid = str(raw.get("warehouse_id") or "")
            try:
                qty = float(raw.get("qty") or 0)
            except (TypeError, ValueError):
                qty = 0.0
            explicit_sid = raw.get("supplier_id") or None
            if explicit_sid:
                explicit_sid = str(explicit_sid)

            base_skip = {
                "goods_id": gid,
                "warehouse_id": wid or None,
                "qty": qty,
                "goods_number": None,
                "goods_name": None,
            }
            if not gid or qty <= 0:
                skipped.append({**base_skip, "reason": "invalid_qty"})
                continue
            if not wid:
                skipped.append({**base_skip, "reason": "missing_warehouse"})
                continue
            goods = goods_map.get(gid)
            if not goods:
                skipped.append({**base_skip, "reason": "goods_not_found"})
                continue
            base_skip["goods_number"] = goods.number
            base_skip["goods_name"] = goods.name
            if not goods.can_purchase:
                skipped.append({**base_skip, "reason": "not_purchasable"})
                continue
            if not goods.unit_id:
                skipped.append({**base_skip, "reason": "missing_unit"})
                continue
            # 行指定 → 批次默认供应商入参 → 商品默认 → 最近 PO
            sid = cls.resolve_supplier(
                gid,
                wid,
                explicit_supplier_id=explicit_sid or default_supplier_id,
                goods_default_supplier_id=(
                    str(goods.default_supplier_id) if goods.default_supplier_id else None
                ),
            )
            if not sid:
                skipped.append({**base_skip, "reason": "missing_supplier"})
                continue

            reserve_key = f"{wid}:{gid}"
            open_map = cls.purchase_in_transit(warehouse_id=wid, goods_ids=[gid])
            open_qty = _d(open_map.get(reserve_key, open_map.get(gid, ZERO))) + reserved[reserve_key]
            delta = Decimal(str(qty)) - open_qty
            if delta <= 0:
                skipped.append({**base_skip, "reason": "already_covered", "qty": float(open_qty)})
                continue
            reserved[reserve_key] += delta

            prepared.append(
                {
                    "goods_id": gid,
                    "warehouse_id": wid,
                    "supplier_id": sid,
                    "qty": delta,
                    "unit_id": str(goods.unit_id),
                    "price": to_decimal(goods.purchase_price),
                    "goods_number": goods.number,
                    "goods_name": goods.name,
                }
            )

        groups: Dict[tuple, List[Dict[str, Any]]] = defaultdict(list)
        for row in prepared:
            groups[(row["warehouse_id"], row["supplier_id"])].append(row)

        created: List[Dict[str, Any]] = []
        with transaction.atomic():
            for (wid, sid), lines in groups.items():
                # 同组同商品合并数量
                merged: Dict[str, Dict[str, Any]] = {}
                for line in lines:
                    gid = line["goods_id"]
                    if gid in merged:
                        merged[gid]["qty"] += line["qty"]
                    else:
                        merged[gid] = dict(line)

                order = (
                    PurchaseOrder.objects.filter(
                        is_deleted=False,
                        warehouse_id=wid,
                        supplier_id=sid,
                        status="draft",
                    )
                    .order_by("-sys_create_datetime")
                    .first()
                )
                appended = order is not None
                if order is None:
                    payload = apply_owner_defaults(
                        {
                            "handler": None,
                            "dept_id": None,
                        },
                        user,
                    )
                    order = PurchaseOrder(
                        number=PurchaseOrder.get_number(),
                        supplier_id=sid,
                        warehouse_id=wid,
                        order_date=date.today(),
                        status="draft",
                        remark="补货清单一键转采购",
                        handler=payload.get("handler"),
                        dept_id=payload.get("dept_id"),
                        sys_creator=user,
                    )
                    order.save()

                for line in merged.values():
                    item = (
                        PurchaseOrderItem.objects.filter(
                            purchase_order=order,
                            goods_id=line["goods_id"],
                            is_deleted=False,
                        )
                        .order_by("-sys_create_datetime")
                        .first()
                    )
                    if item:
                        item.quantity = _d(item.quantity) + line["qty"]
                    else:
                        item = PurchaseOrderItem(
                            purchase_order=order,
                            goods_id=line["goods_id"],
                            quantity=line["qty"],
                            unit_id=line["unit_id"],
                            price=line["price"],
                            discount_rate=ZERO,
                            tax_rate=ZERO,
                        )
                    item.discount_amount, item.tax_amount, item.total_amount = (
                        calc_line_amounts(
                            item.price,
                            item.quantity,
                            item.discount_rate,
                            item.tax_rate,
                        )
                    )
                    item.save()

                total = ZERO
                for item in order.items.filter(is_deleted=False):
                    total += _d(item.total_amount)
                order.total_amount = total
                order.save(update_fields=["total_amount", "sys_update_datetime"])
                created.append(
                    {
                        "id": str(order.id),
                        "number": order.number,
                        "supplier_id": sid,
                        "warehouse_id": wid,
                        "items_count": len(merged),
                        "total_amount": float(total),
                        "appended": appended,
                    }
                )

        return {"created": created, "skipped": skipped}
