# -*- coding: utf-8 -*-
"""效期四档看板：>90 / 61–90 / 31–60 / ≤30 天。"""
from __future__ import annotations

from collections import defaultdict
from decimal import Decimal
from typing import Any, Dict, List, Optional

from django.db.models import Sum
from django.db.models.functions import Coalesce

from core.erp.goods_model import Batch
from core.erp.inventory_health_service import InventoryHealthService, _d

ZERO = Decimal("0")

BANDS = (
    {"key": "safe", "label": ">90天", "min_days": 91, "max_days": None},
    {"key": "watch", "label": "61–90天", "min_days": 61, "max_days": 90},
    {"key": "risk", "label": "31–60天", "min_days": 31, "max_days": 60},
    {"key": "critical", "label": "≤30天", "min_days": 0, "max_days": 30},
)


class ExpiryRiskService:
    """批次效期风险分层。"""

    @classmethod
    def _band_key(cls, remain_days: Optional[int]) -> str:
        if remain_days is None:
            return "unknown"
        if remain_days > 90:
            return "safe"
        if remain_days >= 61:
            return "watch"
        if remain_days >= 31:
            return "risk"
        return "critical"

    @classmethod
    def overview(
        cls,
        warehouse_id: Optional[str] = None,
        category_id: Optional[str] = None,
        limit: int = 50,
    ) -> Dict[str, Any]:
        today = InventoryHealthService._today()
        qs = Batch.objects.filter(
            is_deleted=False,
            has_stock=True,
            remain_quantity__gt=0,
            expiration_date__isnull=False,
        ).select_related("goods", "goods__category", "warehouse")
        if warehouse_id:
            qs = qs.filter(warehouse_id=warehouse_id)
        if category_id:
            qs = qs.filter(goods__category_id=category_id)

        summary = {
            b["key"]: {"key": b["key"], "label": b["label"], "batch_count": 0, "qty": 0.0, "sku_count": 0}
            for b in BANDS
        }
        summary["unknown"] = {
            "key": "unknown",
            "label": "无有效期",
            "batch_count": 0,
            "qty": 0.0,
            "sku_count": 0,
        }

        sku_bands: Dict[str, set] = defaultdict(set)
        critical_items: List[Dict[str, Any]] = []
        risk_items: List[Dict[str, Any]] = []

        # 无有效期批次
        no_exp_qs = Batch.objects.filter(
            is_deleted=False,
            has_stock=True,
            remain_quantity__gt=0,
            expiration_date__isnull=True,
        )
        if warehouse_id:
            no_exp_qs = no_exp_qs.filter(warehouse_id=warehouse_id)
        if category_id:
            no_exp_qs = no_exp_qs.filter(goods__category_id=category_id)
        for row in no_exp_qs.values("goods_id").annotate(qty=Coalesce(Sum("remain_quantity"), ZERO)):
            summary["unknown"]["sku_count"] += 1
            summary["unknown"]["qty"] += float(_d(row["qty"]))
        summary["unknown"]["batch_count"] = no_exp_qs.count()

        for batch in qs.iterator(chunk_size=500):
            remain_days = (batch.expiration_date - today).days
            key = cls._band_key(remain_days)
            qty = float(_d(batch.remain_quantity))
            summary[key]["batch_count"] += 1
            summary[key]["qty"] += qty
            gid = str(batch.goods_id)
            sku_bands[key].add(gid)

            goods = batch.goods
            item = {
                "batch_id": str(batch.id),
                "batch_number": batch.number,
                "goods_id": gid,
                "goods_number": getattr(goods, "number", None),
                "goods_name": getattr(goods, "name", None),
                "category_name": getattr(getattr(goods, "category", None), "name", None),
                "warehouse_id": str(batch.warehouse_id) if batch.warehouse_id else None,
                "warehouse_name": getattr(batch.warehouse, "name", None),
                "remain_quantity": qty,
                "expiration_date": batch.expiration_date.isoformat() if batch.expiration_date else None,
                "remain_days": remain_days,
                "band": key,
                "pause_replenish": key in ("risk", "critical"),
            }
            if key == "critical":
                critical_items.append(item)
            elif key == "risk":
                risk_items.append(item)

        for key, skus in sku_bands.items():
            summary[key]["sku_count"] = len(skus)

        critical_items.sort(key=lambda x: (x["remain_days"], -x["remain_quantity"]))
        risk_items.sort(key=lambda x: (x["remain_days"], -x["remain_quantity"]))
        lim = max(1, min(int(limit), 200))

        return {
            "as_of": today.isoformat(),
            "bands": [summary[b["key"]] for b in BANDS] + [summary["unknown"]],
            "critical_items": critical_items[:lim],
            "risk_items": risk_items[:lim],
            "pause_replenish_hint": "31–60天与≤30天批次占比过高时，补货清单将标记停补",
        }
