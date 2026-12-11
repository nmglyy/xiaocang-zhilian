# -*- coding: utf-8 -*-
"""库存健康度分析（P0）：动销率 / 周转天数 / 库龄 / DOS / 滞销占比 + 三清单。"""
from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal
from typing import Any, Dict, List, Optional, Tuple

from django.db.models import Max
from django.utils import timezone

from core.erp.goods_model import Inventory
from core.erp.sales_model import SalesOutItem
from core.erp.stock_flow_model import StockFlow

ZERO = Decimal("0")
QTY0 = Decimal("0.0001")
ACTIVE_OUT = ("approved", "completed")
AGE_BUCKETS = (
    ("0_30", "0-30天", 0, 30),
    ("31_60", "31-60天", 31, 60),
    ("61_90", "61-90天", 61, 90),
    ("90_plus", "90天以上", 91, 10_000),
)


def _d(v: Any) -> Decimal:
    if v is None:
        return ZERO
    if isinstance(v, Decimal):
        return v
    try:
        return Decimal(str(v))
    except Exception:
        return ZERO


def _pct(num: Decimal, den: Decimal) -> float:
    if den <= 0:
        return 0.0
    return float((num / den * Decimal("100")).quantize(Decimal("0.01")))


def _f(v: Decimal, places: str = "0.01") -> float:
    return float(_d(v).quantize(Decimal(places)))


class InventoryHealthService:
    """基于 Inventory + SalesOut + StockFlow 的库存健康度计算。"""

    @classmethod
    def _today(cls) -> date:
        # USE_TZ=False 时 localdate() 会对 naive datetime 报错
        return timezone.now().date()

    @classmethod
    def _period(cls, days: int) -> Tuple[date, date]:
        end = cls._today()
        start = end - timedelta(days=max(1, int(days)) - 1)
        return start, end

    @classmethod
    def _inventory_qs(
        cls,
        warehouse_id: Optional[str] = None,
        category_id: Optional[str] = None,
        goods_id: Optional[str] = None,
    ):
        qs = Inventory.objects.filter(is_deleted=False, total_quantity__gt=0)
        if warehouse_id:
            qs = qs.filter(warehouse_id=warehouse_id)
        if category_id:
            qs = qs.filter(goods__category_id=category_id)
        if goods_id:
            qs = qs.filter(goods_id=goods_id)
        # 用 values 避免 select_related 拉到库中尚未迁移的 goods 列（如 brand_id）
        return qs.values(
            "goods_id",
            "warehouse_id",
            "total_quantity",
            "unit_cost",
            "goods__number",
            "goods__name",
            "goods__spec",
            "goods__category_id",
            "goods__category__name",
            "goods__unit__name",
            "warehouse__name",
        )

    @classmethod
    def _sales_by_goods(
        cls,
        start: date,
        end: date,
        warehouse_id: Optional[str] = None,
        category_id: Optional[str] = None,
        goods_id: Optional[str] = None,
    ) -> Dict[str, Dict[str, Decimal]]:
        qs = SalesOutItem.objects.filter(
            is_deleted=False,
            sales_out__is_deleted=False,
            sales_out__status__in=ACTIVE_OUT,
            sales_out__out_date__gte=start,
            sales_out__out_date__lte=end,
        )
        if warehouse_id:
            qs = qs.filter(sales_out__warehouse_id=warehouse_id)
        if category_id:
            qs = qs.filter(goods__category_id=category_id)
        if goods_id:
            qs = qs.filter(goods_id=goods_id)

        result: Dict[str, Dict[str, Decimal]] = defaultdict(
            lambda: {"qty": ZERO, "amount": ZERO, "cost": ZERO}
        )
        for item in qs.values(
            "goods_id", "quantity", "total_amount", "cost_price"
        ).iterator(chunk_size=2000):
            gid = str(item["goods_id"])
            qty = _d(item["quantity"])
            result[gid]["qty"] += qty
            result[gid]["amount"] += _d(item["total_amount"])
            cost_price = _d(item["cost_price"])
            result[gid]["cost"] += cost_price * qty if cost_price > 0 else ZERO
        return result

    @classmethod
    def _last_flow_dates(
        cls,
        goods_ids: List[str],
        warehouse_id: Optional[str] = None,
    ) -> Dict[str, date]:
        if not goods_ids:
            return {}
        qs = StockFlow.objects.filter(
            is_deleted=False,
            goods_id__in=goods_ids,
        )
        if warehouse_id:
            qs = qs.filter(warehouse_id=warehouse_id)
        rows = qs.values("goods_id").annotate(last_at=Max("flow_date"))
        out: Dict[str, date] = {}
        for row in rows:
            last_at = row["last_at"]
            if last_at is None:
                continue
            if hasattr(last_at, "date"):
                out[str(row["goods_id"])] = last_at.date()
            else:
                out[str(row["goods_id"])] = last_at
        return out

    @classmethod
    def _sku_rows(
        cls,
        days: int = 30,
        warehouse_id: Optional[str] = None,
        category_id: Optional[str] = None,
        goods_id: Optional[str] = None,
        stale_days: int = 90,
    ) -> List[Dict[str, Any]]:
        start, end = cls._period(days)
        inv_qs = cls._inventory_qs(warehouse_id, category_id, goods_id)
        sales = cls._sales_by_goods(start, end, warehouse_id, category_id, goods_id)

        # 聚合到 SKU（跨仓合计，除非指定仓库）
        agg: Dict[str, Dict[str, Any]] = {}
        for inv in inv_qs.iterator(chunk_size=1000):
            gid = str(inv["goods_id"])
            qty = _d(inv["total_quantity"])
            amount = qty * _d(inv["unit_cost"])
            if gid not in agg:
                cat_id = inv.get("goods__category_id")
                agg[gid] = {
                    "goods_id": gid,
                    "goods_number": inv.get("goods__number") or "",
                    "goods_name": inv.get("goods__name") or "",
                    "goods_spec": inv.get("goods__spec") or "",
                    "category_id": str(cat_id) if cat_id else None,
                    "category_name": inv.get("goods__category__name"),
                    "unit_name": inv.get("goods__unit__name"),
                    "warehouse_id": str(inv["warehouse_id"]) if warehouse_id else None,
                    "warehouse_name": inv.get("warehouse__name") if warehouse_id else None,
                    "stock_qty": ZERO,
                    "stock_amount": ZERO,
                }
            agg[gid]["stock_qty"] += qty
            agg[gid]["stock_amount"] += amount

        goods_ids = list(agg.keys())
        last_flows = cls._last_flow_dates(goods_ids, warehouse_id)
        today = cls._today()
        period_days = max(1, (end - start).days + 1)

        rows: List[Dict[str, Any]] = []
        for gid, base in agg.items():
            s = sales.get(gid) or {"qty": ZERO, "amount": ZERO, "cost": ZERO}
            sold_qty = _d(s["qty"])
            sold_amount = _d(s["amount"])
            sold_cost = _d(s["cost"])
            if sold_cost <= 0 and sold_qty > 0:
                # 无成本时用销售额近似 COGS
                sold_cost = sold_amount

            stock_qty = _d(base["stock_qty"])
            stock_amount = _d(base["stock_amount"])
            daily_qty = sold_qty / Decimal(period_days) if sold_qty > 0 else ZERO
            if daily_qty > 0:
                dos = float((stock_qty / daily_qty).quantize(Decimal("0.1")))
            else:
                dos = None  # 无限 / 滞销

            last_flow = last_flows.get(gid)
            age_days = (today - last_flow).days if last_flow else 9999
            is_moving = sold_qty > 0
            is_stale = (not is_moving) or age_days >= stale_days

            # 周转天数（单 SKU）：库存金额 / 日均销售成本
            daily_cost = sold_cost / Decimal(period_days) if sold_cost > 0 else ZERO
            if daily_cost > 0:
                turnover_days = float((stock_amount / daily_cost).quantize(Decimal("0.1")))
            else:
                turnover_days = None

            rows.append(
                {
                    **base,
                    "stock_qty": _f(stock_qty, "0.0001"),
                    "stock_amount": _f(stock_amount),
                    "sold_qty": _f(sold_qty, "0.0001"),
                    "sold_amount": _f(sold_amount),
                    "sold_cost": _f(sold_cost),
                    "is_moving": is_moving,
                    "dos": dos,
                    "turnover_days": turnover_days,
                    "age_days": age_days if age_days < 9999 else None,
                    "last_flow_date": last_flow.isoformat() if last_flow else None,
                    "is_stale": is_stale,
                }
            )
        return rows

    @classmethod
    def overview(
        cls,
        days: int = 30,
        warehouse_id: Optional[str] = None,
        category_id: Optional[str] = None,
        stale_days: int = 90,
    ) -> Dict[str, Any]:
        start, end = cls._period(days)
        rows = cls._sku_rows(days, warehouse_id, category_id, None, stale_days)
        total_sku = len(rows)
        moving_sku = sum(1 for r in rows if r["is_moving"])
        stock_amount = sum((_d(r["stock_amount"]) for r in rows), ZERO)
        sold_cost = sum((_d(r["sold_cost"]) for r in rows), ZERO)
        stale_amount = sum(
            (_d(r["stock_amount"]) for r in rows if r["is_stale"]), ZERO
        )
        period_days = max(1, (end - start).days + 1)
        daily_cost = sold_cost / Decimal(period_days) if sold_cost > 0 else ZERO
        turnover_days = (
            float((stock_amount / daily_cost).quantize(Decimal("0.1")))
            if daily_cost > 0
            else None
        )

        # 库龄金额分布
        age_dist = []
        for key, label, lo, hi in AGE_BUCKETS:
            amt = ZERO
            cnt = 0
            for r in rows:
                age = r["age_days"]
                if age is None:
                    age = 9999
                if lo <= age <= hi:
                    amt += _d(r["stock_amount"])
                    cnt += 1
            age_dist.append(
                {
                    "key": key,
                    "label": label,
                    "sku_count": cnt,
                    "amount": _f(amt),
                    "amount_ratio": _pct(amt, stock_amount),
                }
            )

        # DOS 汇总：有销量 SKU 的加权（按库存金额）平均
        dos_weighted_num = ZERO
        dos_weighted_den = ZERO
        for r in rows:
            if r["dos"] is not None and _d(r["stock_amount"]) > 0:
                dos_weighted_num += Decimal(str(r["dos"])) * _d(r["stock_amount"])
                dos_weighted_den += _d(r["stock_amount"])
        avg_dos = (
            float((dos_weighted_num / dos_weighted_den).quantize(Decimal("0.1")))
            if dos_weighted_den > 0
            else None
        )

        return {
            "days": days,
            "stale_days": stale_days,
            "start_date": start.isoformat(),
            "end_date": end.isoformat(),
            "warehouse_id": warehouse_id,
            "category_id": category_id,
            "metrics": {
                "sell_through_rate": _pct(Decimal(moving_sku), Decimal(total_sku or 1))
                if total_sku
                else 0.0,
                "moving_sku": moving_sku,
                "total_sku": total_sku,
                "turnover_days": turnover_days,
                "avg_dos": avg_dos,
                "stale_amount": _f(stale_amount),
                "stale_amount_ratio": _pct(stale_amount, stock_amount),
                "stock_amount": _f(stock_amount),
                "sold_cost": _f(sold_cost),
            },
            "age_distribution": age_dist,
        }

    @classmethod
    def drilldown(
        cls,
        level: str = "warehouse",
        days: int = 30,
        warehouse_id: Optional[str] = None,
        category_id: Optional[str] = None,
        stale_days: int = 90,
    ) -> Dict[str, Any]:
        """level: warehouse | category | sku"""
        rows = cls._sku_rows(days, warehouse_id, category_id, None, stale_days)

        if level == "sku":
            items = sorted(rows, key=lambda r: r["stock_amount"], reverse=True)
            return {"level": "sku", "items": items}

        buckets: Dict[str, Dict[str, Any]] = {}
        if level == "category":
            for r in rows:
                key = r.get("category_id") or "none"
                if key not in buckets:
                    buckets[key] = {
                        "id": r.get("category_id"),
                        "name": r.get("category_name") or "未分类",
                        "sku_count": 0,
                        "moving_sku": 0,
                        "stock_amount": ZERO,
                        "sold_amount": ZERO,
                        "stale_amount": ZERO,
                    }
                b = buckets[key]
                b["sku_count"] += 1
                if r["is_moving"]:
                    b["moving_sku"] += 1
                b["stock_amount"] += _d(r["stock_amount"])
                b["sold_amount"] += _d(r["sold_amount"])
                if r["is_stale"]:
                    b["stale_amount"] += _d(r["stock_amount"])
        else:
            # warehouse：需要按仓拆。重新查库存行，不跨仓合并
            start, end = cls._period(days)
            sales = cls._sales_by_goods(start, end, warehouse_id, category_id, None)
            inv_qs = cls._inventory_qs(warehouse_id, category_id, None)
            wh_agg: Dict[str, Dict[str, Any]] = {}
            for inv in inv_qs.iterator(chunk_size=1000):
                wid = str(inv["warehouse_id"])
                gid = str(inv["goods_id"])
                if wid not in wh_agg:
                    wh_agg[wid] = {
                        "id": wid,
                        "name": inv.get("warehouse__name") or wid,
                        "goods_seen": set(),
                        "moving_goods": set(),
                        "stock_amount": ZERO,
                        "sold_amount": ZERO,
                        "stale_amount": ZERO,
                    }
                b = wh_agg[wid]
                b["goods_seen"].add(gid)
                qty = _d(inv["total_quantity"])
                amt = qty * _d(inv["unit_cost"])
                b["stock_amount"] += amt
                s = sales.get(gid)
                if s and _d(s["qty"]) > 0:
                    b["moving_goods"].add(gid)
                if not s or _d(s["qty"]) <= 0:
                    b["stale_amount"] += amt

            # 销售额按 SKU 只计一次：挂到第一个遇到的仓已不严谨；改为公司级销量不分摊到仓
            # 这里 sold_amount 用该仓库存 SKU 的销量合计（SKU 多仓会重复计，标注为近似）
            for wid, b in wh_agg.items():
                sold = ZERO
                for gid in b["goods_seen"]:
                    s = sales.get(gid)
                    if s:
                        sold += _d(s["amount"])
                b["sold_amount"] = sold

            items = []
            for b in wh_agg.values():
                sku_count = len(b["goods_seen"])
                moving = len(b["moving_goods"])
                stock_amt = _d(b["stock_amount"])
                items.append(
                    {
                        "id": b["id"],
                        "name": b["name"],
                        "sku_count": sku_count,
                        "moving_sku": moving,
                        "sell_through_rate": _pct(Decimal(moving), Decimal(sku_count or 1)),
                        "stock_amount": _f(stock_amt),
                        "sold_amount": _f(_d(b["sold_amount"])),
                        "stale_amount": _f(_d(b["stale_amount"])),
                        "stale_amount_ratio": _pct(_d(b["stale_amount"]), stock_amt),
                    }
                )
            items.sort(key=lambda x: x["stock_amount"], reverse=True)
            return {"level": "warehouse", "items": items, "note": "仓级销量按 SKU 归属近似，多仓同 SKU 可能重复"}

        items = []
        for b in buckets.values():
            stock_amt = _d(b["stock_amount"])
            items.append(
                {
                    "id": b["id"],
                    "name": b["name"],
                    "sku_count": b["sku_count"],
                    "moving_sku": b["moving_sku"],
                    "sell_through_rate": _pct(
                        Decimal(b["moving_sku"]), Decimal(b["sku_count"] or 1)
                    ),
                    "stock_amount": _f(stock_amt),
                    "sold_amount": _f(_d(b["sold_amount"])),
                    "stale_amount": _f(_d(b["stale_amount"])),
                    "stale_amount_ratio": _pct(_d(b["stale_amount"]), stock_amt),
                }
            )
        items.sort(key=lambda x: x["stock_amount"], reverse=True)
        return {"level": level, "items": items}

    @classmethod
    def top_lists(
        cls,
        days: int = 30,
        warehouse_id: Optional[str] = None,
        category_id: Optional[str] = None,
        limit: int = 20,
        stale_days: int = 90,
    ) -> Dict[str, Any]:
        rows = cls._sku_rows(days, warehouse_id, category_id, None, stale_days)
        limit = max(1, min(int(limit), 100))

        high_moving = sorted(
            [r for r in rows if r["is_moving"]],
            key=lambda r: (r["sold_amount"], r["sold_qty"]),
            reverse=True,
        )[:limit]

        low_moving = sorted(
            [r for r in rows if not r["is_moving"] or (r["dos"] is None or (r["dos"] or 0) > 90)],
            key=lambda r: (0 if not r["is_moving"] else 1, -r["stock_amount"]),
        )[:limit]

        low_high_stock = sorted(
            [
                r
                for r in rows
                if (not r["is_moving"] or (r["dos"] is not None and r["dos"] > 60))
                and r["stock_amount"] > 0
            ],
            key=lambda r: r["stock_amount"],
            reverse=True,
        )[:limit]

        return {
            "days": days,
            "limit": limit,
            "high_moving": high_moving,
            "low_moving": low_moving,
            "low_moving_high_stock": low_high_stock,
        }
