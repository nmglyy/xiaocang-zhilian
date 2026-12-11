# -*- coding: utf-8 -*-
"""库存健康度分析 + 预警 API"""
from typing import Any, Dict, Optional

from ninja import Query, Router, Schema
from ninja.errors import HttpError

from core.erp.expiry_risk_service import ExpiryRiskService
from core.erp.inventory_health_alert_service import InventoryHealthAlertService
from core.erp.inventory_health_service import InventoryHealthService
from core.erp.replenishment_service import ReplenishmentService

router = Router()


class InventoryHealthFilters(Schema):
    days: int = 30
    warehouse_id: Optional[str] = None
    category_id: Optional[str] = None
    stale_days: int = 90
    level: str = "warehouse"  # warehouse | category | sku
    limit: int = 20


class AlertListFilters(Schema):
    status: str = "active"  # active/open/doing/done/ignored/all
    level: Optional[str] = None
    action: Optional[str] = None
    warehouse_id: Optional[str] = None
    page: int = 1
    page_size: int = 20


class AlertRefreshIn(Schema):
    days: Optional[int] = None
    warehouse_id: Optional[str] = None
    category_id: Optional[str] = None


class AlertUpdateIn(Schema):
    status: Optional[str] = None
    owner_id: Optional[str] = None
    remark: Optional[str] = None
    due_date: Optional[str] = None


class AlertRulesIn(Schema):
    days: Optional[int] = None
    stale_days: Optional[int] = None
    dos_low_yellow: Optional[float] = None
    dos_low_red: Optional[float] = None
    dos_high_yellow: Optional[float] = None
    dos_high_red: Optional[float] = None
    age_yellow: Optional[int] = None
    age_red: Optional[int] = None
    stale_amount_yellow: Optional[float] = None
    stale_amount_red: Optional[float] = None
    target_dos: Optional[float] = None
    due_days_red: Optional[int] = None
    due_days_yellow: Optional[int] = None
    default_lead_time_days: Optional[int] = None
    default_safety_days: Optional[int] = None


@router.get("/inventory-health/overview", summary="库存健康度总览（五指标+库龄）")
def inventory_health_overview(request, filters: InventoryHealthFilters = Query(...)):
    return InventoryHealthService.overview(
        days=filters.days,
        warehouse_id=filters.warehouse_id,
        category_id=filters.category_id,
        stale_days=filters.stale_days,
    )


@router.get("/inventory-health/drilldown", summary="库存健康度下钻（仓/品类/SKU）")
def inventory_health_drilldown(request, filters: InventoryHealthFilters = Query(...)):
    level = filters.level if filters.level in ("warehouse", "category", "sku") else "warehouse"
    return InventoryHealthService.drilldown(
        level=level,
        days=filters.days,
        warehouse_id=filters.warehouse_id,
        category_id=filters.category_id,
        stale_days=filters.stale_days,
    )


@router.get("/inventory-health/top-lists", summary="高动销/低动销/低动销高库存 TOP")
def inventory_health_top_lists(request, filters: InventoryHealthFilters = Query(...)):
    return InventoryHealthService.top_lists(
        days=filters.days,
        warehouse_id=filters.warehouse_id,
        category_id=filters.category_id,
        limit=filters.limit,
        stale_days=filters.stale_days,
    )


@router.get("/inventory-health/alert-rules", summary="获取库存健康度红黄线规则")
def get_alert_rules(request):
    return InventoryHealthAlertService.get_rules()


@router.put("/inventory-health/alert-rules", summary="更新库存健康度红黄线规则")
def update_alert_rules(request, data: AlertRulesIn):
    payload: Dict[str, Any] = data.model_dump(exclude_none=True)
    return InventoryHealthAlertService.update_rules(payload)


@router.get("/inventory-health/alerts", summary="库存健康度预警列表")
def list_health_alerts(request, filters: AlertListFilters = Query(...)):
    return InventoryHealthAlertService.list_alerts(
        status=filters.status,
        level=filters.level,
        action=filters.action,
        warehouse_id=filters.warehouse_id,
        page=filters.page,
        page_size=filters.page_size,
    )


@router.post("/inventory-health/alerts/refresh", summary="刷新库存健康度预警")
def refresh_health_alerts(request, data: AlertRefreshIn):
    try:
        return InventoryHealthAlertService.refresh(
            days=data.days,
            warehouse_id=data.warehouse_id,
            category_id=data.category_id,
        )
    except Exception as exc:
        raise HttpError(500, str(exc)) from exc


@router.put("/inventory-health/alerts/{alert_id}", summary="更新库存健康度预警")
def update_health_alert(request, alert_id: str, data: AlertUpdateIn):
    from core.erp.inventory_health_model import InventoryHealthAlert

    try:
        return InventoryHealthAlertService.update_alert(
            alert_id,
            status=data.status,
            owner_id=data.owner_id,
            remark=data.remark,
            due_date=data.due_date,
        )
    except InventoryHealthAlert.DoesNotExist as exc:
        raise HttpError(404, "预警不存在") from exc
    except ValueError as exc:
        raise HttpError(400, str(exc)) from exc
    except Exception as exc:
        raise HttpError(500, str(exc)) from exc


class ReplenishFilters(Schema):
    days: int = 30
    warehouse_id: Optional[str] = None
    category_id: Optional[str] = None
    pause_near_expiry_days: int = 60
    limit: int = 100


class ExpiryRiskFilters(Schema):
    warehouse_id: Optional[str] = None
    category_id: Optional[str] = None
    limit: int = 50


@router.get("/inventory-health/replenishment", summary="补货清单（建议量−采购在途净缺口）")
def inventory_health_replenishment(request, filters: ReplenishFilters = Query(...)):
    return ReplenishmentService.replenishment_list(
        days=filters.days,
        warehouse_id=filters.warehouse_id,
        category_id=filters.category_id,
        pause_near_expiry_days=filters.pause_near_expiry_days,
        limit=filters.limit,
    )


@router.get("/inventory-health/expiry-risk", summary="效期四档风险看板")
def inventory_health_expiry_risk(request, filters: ExpiryRiskFilters = Query(...)):
    return ExpiryRiskService.overview(
        warehouse_id=filters.warehouse_id,
        category_id=filters.category_id,
        limit=filters.limit,
    )


class ReplenishToPurchaseItemIn(Schema):
    goods_id: str
    warehouse_id: str
    qty: float
    supplier_id: Optional[str] = None


class ReplenishToPurchaseIn(Schema):
    items: list[ReplenishToPurchaseItemIn]
    default_supplier_id: Optional[str] = None


@router.post(
    "/inventory-health/replenishment/to-purchase",
    summary="补货清单一键转采购草稿",
)
def replenishment_to_purchase(request, data: ReplenishToPurchaseIn):
    if not data.items:
        raise HttpError(400, "请选择至少一条补货明细")
    try:
        return ReplenishmentService.to_purchase_orders(
            [item.model_dump() for item in data.items],
            user=getattr(request, "auth", None),
            default_supplier_id=data.default_supplier_id,
        )
    except Exception as exc:
        raise HttpError(500, str(exc)) from exc
