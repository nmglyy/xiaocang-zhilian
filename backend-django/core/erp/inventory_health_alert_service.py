# -*- coding: utf-8 -*-
"""库存健康度预警：红黄线规则 + 刷新落库。"""
from __future__ import annotations

from datetime import timedelta
from decimal import Decimal
from typing import Any, Dict, List, Optional, Tuple

from django.db import transaction
from django.utils import timezone

from core.erp.goods_model import Inventory
from core.erp.inventory_health_model import InventoryHealthAlert
from core.erp.inventory_health_service import InventoryHealthService, _d, _f
from core.erp.purchase_model import PurchaseOrderItem
from core.system_config.system_config_service import SystemConfigService

RULE_GROUP = "inventory_health"

DEFAULT_RULES: Dict[str, str] = {
    "days": "30",
    "stale_days": "90",
    "dos_low_yellow": "14",
    "dos_low_red": "7",
    "dos_high_yellow": "60",
    "dos_high_red": "90",
    "age_yellow": "60",
    "age_red": "90",
    "stale_amount_yellow": "5000",
    "stale_amount_red": "20000",
    "target_dos": "30",
    "due_days_red": "3",
    "due_days_yellow": "7",
    # 轻量 ROP 默认：覆盖天数 = 提前期 + 安全天数
    "default_lead_time_days": "7",
    "default_safety_days": "7",
}


def _to_float(raw: Any, default: float) -> float:
    try:
        return float(raw)
    except (TypeError, ValueError):
        return default


def _to_int(raw: Any, default: int) -> int:
    try:
        return int(float(raw))
    except (TypeError, ValueError):
        return default


class InventoryHealthAlertService:
    @classmethod
    def get_rules(cls) -> Dict[str, Any]:
        raw = SystemConfigService.get_group_raw(RULE_GROUP) or {}
        merged = {**DEFAULT_RULES, **{k: str(v) for k, v in raw.items() if v is not None}}
        return {
            "days": _to_int(merged.get("days"), 30),
            "stale_days": _to_int(merged.get("stale_days"), 90),
            "dos_low_yellow": _to_float(merged.get("dos_low_yellow"), 14),
            "dos_low_red": _to_float(merged.get("dos_low_red"), 7),
            "dos_high_yellow": _to_float(merged.get("dos_high_yellow"), 60),
            "dos_high_red": _to_float(merged.get("dos_high_red"), 90),
            "age_yellow": _to_int(merged.get("age_yellow"), 60),
            "age_red": _to_int(merged.get("age_red"), 90),
            "stale_amount_yellow": _to_float(merged.get("stale_amount_yellow"), 5000),
            "stale_amount_red": _to_float(merged.get("stale_amount_red"), 20000),
            "target_dos": _to_float(merged.get("target_dos"), 30),
            "due_days_red": _to_int(merged.get("due_days_red"), 3),
            "due_days_yellow": _to_int(merged.get("due_days_yellow"), 7),
            "default_lead_time_days": _to_int(merged.get("default_lead_time_days"), 7),
            "default_safety_days": _to_int(merged.get("default_safety_days"), 7),
        }

    @classmethod
    def update_rules(cls, payload: Dict[str, Any]) -> Dict[str, Any]:
        allowed = set(DEFAULT_RULES.keys())
        clean = {
            k: str(v)
            for k, v in (payload or {}).items()
            if k in allowed and v is not None
        }
        if clean:
            SystemConfigService.set_values(RULE_GROUP, clean)
        return cls.get_rules()

    @classmethod
    def _evaluate_row(cls, row: Dict[str, Any], rules: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        dos = row.get("dos")
        age = row.get("age_days")
        if age is None:
            age = 9999
        stock_amount = float(row.get("stock_amount") or 0)
        is_moving = bool(row.get("is_moving"))
        sold_qty = float(row.get("sold_qty") or 0)
        stock_qty = float(row.get("stock_qty") or 0)
        period_days = max(1, int(rules["days"]))
        daily_qty = sold_qty / period_days if sold_qty > 0 else 0.0

        tags: List[str] = []
        level: Optional[str] = None
        action: Optional[str] = None
        action_label = ""

        low_stock_risk = False
        clear_risk = False

        # 高动销 + 低 DOS → 补货
        if is_moving and dos is not None:
            if dos <= rules["dos_low_red"]:
                tags.append(f"DOS≤{int(rules['dos_low_red'])}")
                low_stock_risk = True
                level = "red"
            elif dos <= rules["dos_low_yellow"]:
                tags.append(f"DOS≤{int(rules['dos_low_yellow'])}")
                low_stock_risk = True
                level = level or "yellow"

        # 低/无动销 + 高 DOS / 库龄 / 金额 → 清理
        high_dos = dos is None or dos >= rules["dos_high_yellow"]
        if (not is_moving) or high_dos:
            if not is_moving:
                tags.append("无动销")
            if dos is None:
                tags.append("DOS无限")
            elif dos >= rules["dos_high_red"]:
                tags.append(f"DOS≥{int(rules['dos_high_red'])}")
                clear_risk = True
                level = "red"
            elif dos >= rules["dos_high_yellow"]:
                tags.append(f"DOS≥{int(rules['dos_high_yellow'])}")
                clear_risk = True
                level = level or "yellow"

        if age >= rules["age_red"]:
            tags.append(f"库龄≥{rules['age_red']}天")
            clear_risk = True
            level = "red"
        elif age >= rules["age_yellow"]:
            tags.append(f"库龄≥{rules['age_yellow']}天")
            clear_risk = True
            level = level or "yellow"

        if stock_amount >= rules["stale_amount_red"] and (not is_moving or high_dos):
            tags.append("滞销金额高")
            clear_risk = True
            level = "red"
        elif stock_amount >= rules["stale_amount_yellow"] and (not is_moving or high_dos):
            tags.append("滞销金额偏高")
            clear_risk = True
            level = level or "yellow"

        if not tags or level is None:
            return None

        # 动作优先级：补货 > 清理类
        if low_stock_risk and is_moving:
            action = "replenish"
            action_label = "建议补货"
            suggest = max(0.0, rules["target_dos"] * daily_qty - stock_qty)
        elif clear_risk:
            if stock_amount >= rules["stale_amount_red"] or (age >= rules["age_red"] and not is_moving):
                action = "scrap"
                action_label = "建议报废/其他出库"
            elif not is_moving and stock_amount >= rules["stale_amount_yellow"]:
                action = "promote"
                action_label = "建议促销清理"
            else:
                action = "transfer"
                action_label = "建议调拨消化"
            suggest = stock_qty
        else:
            action = "watch"
            action_label = "建议关注"
            suggest = 0.0

        # 同时命中补货与清理时，补货优先（爆款缺货更紧急）
        if low_stock_risk and is_moving:
            action = "replenish"
            action_label = "建议补货"
            # 去掉清理向标签冲突感：保留 DOS 低相关
            tags = [t for t in tags if not t.startswith("DOS≥") and t != "DOS无限"]
            if f"DOS≤{int(rules['dos_low_red'])}" not in tags and f"DOS≤{int(rules['dos_low_yellow'])}" not in tags:
                tags.insert(0, "低DOS")
            suggest = max(0.0, rules["target_dos"] * daily_qty - stock_qty)
            if dos is not None and dos <= rules["dos_low_red"]:
                level = "red"
            else:
                level = "yellow"

        due_days = rules["due_days_red"] if level == "red" else rules["due_days_yellow"]
        due_date = InventoryHealthService._today() + timedelta(days=due_days)

        return {
            "level": level,
            "action": action,
            "action_label": action_label,
            "reason_tags": tags[:8],
            "suggest_qty": round(suggest, 4),
            "due_date": due_date,
            "metrics_snapshot": {
                "dos": dos,
                "age_days": row.get("age_days"),
                "stock_qty": row.get("stock_qty"),
                "stock_amount": row.get("stock_amount"),
                "sold_qty": row.get("sold_qty"),
                "sold_amount": row.get("sold_amount"),
                "is_moving": is_moving,
                "last_flow_date": row.get("last_flow_date"),
            },
        }

    @classmethod
    def _resolve_owner_id(cls, goods_id: str, warehouse_id: Optional[str]) -> Optional[str]:
        if warehouse_id:
            from core.erp.base_model import Warehouse

            wh = (
                Warehouse.objects.filter(id=warehouse_id, is_deleted=False)
                .values_list("manager_id", flat=True)
                .first()
            )
            if wh:
                return str(wh)
        poi = (
            PurchaseOrderItem.objects.filter(
                goods_id=goods_id,
                is_deleted=False,
                purchase_order__is_deleted=False,
            )
            .exclude(purchase_order__status="cancelled")
            .order_by("-purchase_order__order_date", "-sys_create_datetime")
            .values_list("purchase_order__sys_creator_id", flat=True)
            .first()
        )
        return str(poi) if poi else None

    @classmethod
    def _fingerprint(cls, goods_id: str, warehouse_id: Optional[str], action: str) -> str:
        return f"{goods_id}|{warehouse_id or '-'}|{action}"

    @classmethod
    def refresh(
        cls,
        days: Optional[int] = None,
        warehouse_id: Optional[str] = None,
        category_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        rules = cls.get_rules()
        period_days = days or rules["days"]
        stale_days = rules["stale_days"]

        warehouse_ids: List[Optional[str]]
        if warehouse_id:
            warehouse_ids = [warehouse_id]
        else:
            warehouse_ids = list(
                Inventory.objects.filter(is_deleted=False, total_quantity__gt=0)
                .values_list("warehouse_id", flat=True)
                .distinct()
            )
            if not warehouse_ids:
                warehouse_ids = [None]

        from core.erp.base_model import Supplier
        from core.erp.goods_model import Goods
        from core.erp.replenishment_service import ReplenishmentService

        supplier_lead_map = {
            str(r["id"]): int(r["lead_time_days"] or 0)
            for r in Supplier.objects.filter(is_deleted=False).values("id", "lead_time_days")
        }

        candidates: List[Tuple[Dict[str, Any], Dict[str, Any]]] = []
        for wid in warehouse_ids:
            wid_s = str(wid) if wid else None
            rows = InventoryHealthService._sku_rows(
                days=period_days,
                warehouse_id=wid_s,
                category_id=category_id,
                stale_days=stale_days,
            )
            gids = [r["goods_id"] for r in rows]
            goods_params = {
                str(g["id"]): g
                for g in Goods.objects.filter(id__in=gids, is_deleted=False).values(
                    "id", "lead_time_days", "safety_days", "default_supplier_id"
                )
            } if gids else {}
            in_transit = ReplenishmentService.purchase_in_transit(
                warehouse_id=wid_s, goods_ids=gids
            ) if gids else {}
            near_map = ReplenishmentService.near_expiry_qty_by_goods(
                warehouse_id=wid_s, within_days=60, goods_ids=gids
            ) if gids else {}

            for row in rows:
                judged = cls._evaluate_row(row, rules)
                gid = row["goods_id"]
                sold_qty = float(row.get("sold_qty") or 0)
                stock_qty = float(row.get("stock_qty") or 0)
                daily = sold_qty / max(1, period_days) if sold_qty > 0 else 0.0
                transit = float(in_transit.get(gid, 0) or 0)
                if wid_s:
                    transit = float(
                        in_transit.get(f"{wid_s}:{gid}", in_transit.get(gid, 0)) or 0
                    )

                # 轻量 ROP：动销且库存+在途低于再订货点 → 补货
                if daily > 0 and row.get("is_moving"):
                    gp = goods_params.get(gid) or {}
                    rop_p = ReplenishmentService.resolve_rop_params(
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
                    available = stock_qty + transit
                    net = max(0.0, rop - available)
                    below_rop = available < rop
                    if below_rop:
                        due_days = rules["due_days_red"] if (
                            available / daily <= rules["dos_low_red"]
                        ) else rules["due_days_yellow"]
                        level = "red" if available / daily <= rules["dos_low_red"] else "yellow"
                        if not judged or judged.get("action") in ("watch", "replenish"):
                            judged = judged or {
                                "level": level,
                                "action": "replenish",
                                "action_label": "建议补货",
                                "reason_tags": [],
                                "suggest_qty": 0.0,
                                "due_date": InventoryHealthService._today()
                                + timedelta(days=due_days),
                                "metrics_snapshot": {
                                    "dos": row.get("dos"),
                                    "age_days": row.get("age_days"),
                                    "stock_qty": row.get("stock_qty"),
                                    "stock_amount": row.get("stock_amount"),
                                    "sold_qty": row.get("sold_qty"),
                                    "sold_amount": row.get("sold_amount"),
                                    "is_moving": True,
                                    "last_flow_date": row.get("last_flow_date"),
                                },
                            }
                            judged["action"] = "replenish"
                            judged["action_label"] = "建议补货"
                            judged["level"] = level
                            judged["suggest_qty"] = round(net, 4)
                            tags = list(judged.get("reason_tags") or [])
                            tags = [t for t in tags if not str(t).startswith("ROP")]
                            tags.insert(0, f"低于ROP({round(rop, 2)})")
                            tags.append(
                                f"覆盖{cover_days}天(L{rop_p['lead_time_days']}+S{rop_p['safety_days']})"
                            )
                            judged["reason_tags"] = tags[:8]
                            snap = judged.setdefault("metrics_snapshot", {})
                            snap["rop"] = round(rop, 4)
                            snap["cover_days"] = cover_days
                            snap["lead_time_days"] = rop_p["lead_time_days"]
                            snap["safety_days"] = rop_p["safety_days"]
                            snap["in_transit_qty"] = round(transit, 4)
                            snap["gross_suggest_qty"] = round(max(0.0, rop - stock_qty), 4)

                if not judged:
                    continue

                if judged["action"] == "replenish":
                    snap = judged.setdefault("metrics_snapshot", {})
                    if "in_transit_qty" not in snap:
                        # 非 ROP 路径（仅 DOS）：仍扣在途
                        gross = float(judged["suggest_qty"] or 0)
                        net = max(0.0, gross - transit)
                        snap["in_transit_qty"] = round(transit, 4)
                        snap["gross_suggest_qty"] = round(gross, 4)
                        judged["suggest_qty"] = round(net, 4)
                    near_qty = float(near_map.get(gid, 0) or 0)
                    stock = stock_qty or 0.0001
                    pause = near_qty / stock >= 0.3 and near_qty > 0
                    if pause:
                        judged["suggest_qty"] = 0.0
                        judged["action"] = "watch"
                        judged["action_label"] = "临期停补"
                        judged["reason_tags"] = (judged.get("reason_tags") or []) + [
                            f"临期占比{round(near_qty / stock * 100, 1)}%"
                        ]
                        snap["near_expiry_qty"] = round(near_qty, 4)
                        snap["pause_replenish"] = True
                    elif float(judged.get("suggest_qty") or 0) <= 0:
                        continue
                    else:
                        if transit > 0 and f"在途{round(transit, 2)}" not in (
                            judged.get("reason_tags") or []
                        ):
                            judged["reason_tags"] = (judged.get("reason_tags") or []) + [
                                f"在途{round(transit, 2)}"
                            ]
                candidates.append((row, judged))

        now = timezone.now()
        active_fps = set()
        created = updated = 0

        with transaction.atomic():
            for row, judged in candidates:
                gid = row["goods_id"]
                wid = row.get("warehouse_id")
                fp = cls._fingerprint(gid, wid, judged["action"])
                active_fps.add(fp)
                owner_id = cls._resolve_owner_id(gid, wid)
                alert = (
                    InventoryHealthAlert.objects.filter(
                        fingerprint=fp, status__in=["open", "doing"]
                    )
                    .order_by("-last_detected_at")
                    .first()
                )
                if alert:
                    alert.level = judged["level"]
                    alert.action_label = judged["action_label"]
                    alert.reason_tags = judged["reason_tags"]
                    alert.metrics_snapshot = judged["metrics_snapshot"]
                    alert.suggest_qty = Decimal(str(judged["suggest_qty"]))
                    alert.due_date = judged["due_date"]
                    alert.period_days = period_days
                    if owner_id and not alert.owner_id:
                        alert.owner_id = owner_id
                    alert.last_detected_at = now
                    alert.save()
                    updated += 1
                else:
                    InventoryHealthAlert.objects.create(
                        goods_id=gid,
                        warehouse_id=wid,
                        level=judged["level"],
                        action=judged["action"],
                        action_label=judged["action_label"],
                        reason_tags=judged["reason_tags"],
                        metrics_snapshot=judged["metrics_snapshot"],
                        suggest_qty=Decimal(str(judged["suggest_qty"])),
                        owner_id=owner_id,
                        due_date=judged["due_date"],
                        status="open",
                        period_days=period_days,
                        fingerprint=fp,
                        last_detected_at=now,
                    )
                    created += 1

            # 未再命中的 open/doing 自动关闭
            qs = InventoryHealthAlert.objects.filter(status__in=["open", "doing"])
            if warehouse_id:
                qs = qs.filter(warehouse_id=warehouse_id)
            if category_id:
                qs = qs.filter(goods__category_id=category_id)
            resolved = 0
            for alert in qs.exclude(fingerprint__in=list(active_fps) or ["__none__"]):
                alert.status = "done"
                alert.resolved_at = now
                alert.save(update_fields=["status", "resolved_at", "sys_update_datetime"])
                resolved += 1

        return {
            "created": created,
            "updated": updated,
            "resolved": resolved,
            "active": len(active_fps),
            "days": period_days,
        }

    @classmethod
    def list_alerts(
        cls,
        status: str = "open",
        level: Optional[str] = None,
        action: Optional[str] = None,
        warehouse_id: Optional[str] = None,
        page: int = 1,
        page_size: int = 20,
    ) -> Dict[str, Any]:
        qs = InventoryHealthAlert.objects.filter(is_deleted=False).select_related(
            "warehouse", "owner"
        ).only(
            "id",
            "level",
            "action",
            "action_label",
            "reason_tags",
            "metrics_snapshot",
            "suggest_qty",
            "status",
            "due_date",
            "period_days",
            "remark",
            "last_detected_at",
            "goods_id",
            "warehouse_id",
            "owner_id",
            "warehouse__id",
            "warehouse__name",
            "owner__id",
            "owner__name",
            "owner__username",
        )
        if status and status != "all":
            if status == "active":
                qs = qs.filter(status__in=["open", "doing"])
            else:
                qs = qs.filter(status=status)
        if level:
            qs = qs.filter(level=level)
        if action:
            qs = qs.filter(action=action)
        if warehouse_id:
            qs = qs.filter(warehouse_id=warehouse_id)

        total = qs.count()
        active_qs = InventoryHealthAlert.objects.filter(
            is_deleted=False, status__in=["open", "doing"]
        )
        if warehouse_id:
            active_qs = active_qs.filter(warehouse_id=warehouse_id)
        cards = {
            "red": active_qs.filter(level="red").count(),
            "yellow": active_qs.filter(level="yellow").count(),
            "replenish": active_qs.filter(action="replenish").count(),
            "clear": active_qs.filter(action__in=["promote", "transfer", "scrap"]).count(),
            "open": active_qs.filter(status="open").count(),
            "doing": active_qs.filter(status="doing").count(),
        }

        page = max(1, int(page))
        page_size = max(1, min(int(page_size), 100))
        start = (page - 1) * page_size
        rows = []
        # goods 单独 values，避免 brand_id 等未迁移列
        page_qs = list(
            qs.order_by("-level", "due_date", "-last_detected_at")[start : start + page_size]
        )
        goods_ids = [str(a.goods_id) for a in page_qs if a.goods_id]
        goods_map: Dict[str, Dict[str, Any]] = {}
        if goods_ids:
            from core.erp.goods_model import Goods

            for g in Goods.objects.filter(id__in=goods_ids).values(
                "id", "number", "name", "category__name"
            ):
                goods_map[str(g["id"])] = g

        for a in page_qs:
            snap = a.metrics_snapshot or {}
            g = goods_map.get(str(a.goods_id), {})
            rows.append(
                {
                    "id": str(a.id),
                    "level": a.level,
                    "action": a.action,
                    "action_label": a.action_label,
                    "reason_tags": a.reason_tags or [],
                    "status": a.status,
                    "goods_id": str(a.goods_id),
                    "goods_number": g.get("number") or "",
                    "goods_name": g.get("name") or "",
                    "category_name": g.get("category__name"),
                    "warehouse_id": str(a.warehouse_id) if a.warehouse_id else None,
                    "warehouse_name": a.warehouse.name if a.warehouse_id else None,
                    "owner_id": str(a.owner_id) if a.owner_id else None,
                    "owner_name": getattr(a.owner, "name", None) or getattr(a.owner, "username", None),
                    "due_date": a.due_date.isoformat() if a.due_date else None,
                    "suggest_qty": _f(a.suggest_qty, "0.0001"),
                    "stock_qty": snap.get("stock_qty"),
                    "stock_amount": snap.get("stock_amount"),
                    "dos": snap.get("dos"),
                    "age_days": snap.get("age_days"),
                    "period_days": a.period_days,
                    "remark": a.remark,
                    "last_detected_at": a.last_detected_at.isoformat() if a.last_detected_at else None,
                    "jump": cls._jump_meta(a),
                }
            )
        return {"cards": cards, "total": total, "page": page, "page_size": page_size, "items": rows}

    @classmethod
    def _jump_meta(cls, alert: InventoryHealthAlert) -> Dict[str, Any]:
        q = {
            "goods_id": str(alert.goods_id),
            "warehouse_id": str(alert.warehouse_id) if alert.warehouse_id else "",
            "suggest_qty": str(alert.suggest_qty or 0),
            "alert_id": str(alert.id),
        }
        if alert.action == "replenish":
            return {"path": "/erp/purchase/order", "query": q, "label": "去补货"}
        if alert.action == "transfer":
            return {"path": "/erp/warehouse/stock-transfer", "query": q, "label": "去调拨"}
        if alert.action == "scrap":
            return {"path": "/erp/warehouse/stock-out", "query": q, "label": "其他出库"}
        if alert.action == "promote":
            return {"path": "/erp/sales/order", "query": q, "label": "去开单促销"}
        return {"path": "/erp/report/inventory-health", "query": q, "label": "查看分析"}

    @classmethod
    def update_alert(
        cls,
        alert_id: str,
        *,
        status: Optional[str] = None,
        owner_id: Optional[str] = None,
        remark: Optional[str] = None,
        due_date: Optional[str] = None,
    ) -> Dict[str, Any]:
        alert = InventoryHealthAlert.objects.select_related(
            "goods", "warehouse", "owner"
        ).get(id=alert_id, is_deleted=False)
        if status:
            if status not in dict(InventoryHealthAlert.STATUS_CHOICES):
                raise ValueError("无效状态")
            alert.status = status
            if status in ("done", "ignored"):
                alert.resolved_at = timezone.now()
            elif status in ("open", "doing"):
                alert.resolved_at = None
        if owner_id is not None:
            alert.owner_id = owner_id or None
        if remark is not None:
            alert.remark = remark
        if due_date is not None:
            from datetime import date as date_cls

            alert.due_date = date_cls.fromisoformat(due_date) if due_date else None
        alert.save()
        rows = cls.list_alerts(status="all", page=1, page_size=200)
        for it in rows["items"]:
            if it["id"] == str(alert_id):
                return it
        return {"id": str(alert_id)}
