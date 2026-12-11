from datetime import datetime, time, timedelta
from decimal import Decimal
from typing import List

from django.db.models import DateTimeField, DecimalField, ExpressionWrapper, F, Max, Sum, Value
from django.db.models.functions import Coalesce
from ninja import Query, Router
from ninja.pagination import paginate
from common.fu_pagination import MyPagination

from core.erp.base_model import Client, Supplier
from core.erp.dashboard_schema import (
    DashboardWarningDetailSchema,
    DashboardOverviewSchema,
    DashboardRankingItemSchema,
    DashboardRankingsSchema,
    DashboardTodoItemSchema,
    DashboardTodosSchema,
    DashboardTrendPointSchema,
    DashboardTrendsSchema,
    DashboardWarningCardSchema,
    DashboardWarningItemSchema,
    DashboardWarningsSchema,
)
from core.erp.finance_model import Payment, Receipt
from core.erp.goods_model import Batch, Inventory
from core.erp.purchase_model import PurchaseOrder
from core.erp.sales_model import SalesOrder
from core.workflow.ticket_models import TicketApprovalRecord, TicketCustomField, TicketRecord
from core.workflow.workflow_models import State, Workflow

router = Router()


BUSINESS_FIELD_KEYS = ("business_type", "business_id", "business_number", "business_status")
BUSINESS_ACTIVE_STATUSES = ("approved", "processing", "completed")


def _today():
    from django.conf import settings
    from django.utils import timezone

    if settings.USE_TZ:
        return timezone.localdate()
    return timezone.now().date()


def _get_ticket_field_map(ticket_ids: List[str]) -> dict:
    if not ticket_ids:
        return {}
    rows = TicketCustomField.objects.filter(ticket_id__in=ticket_ids, field_key__in=BUSINESS_FIELD_KEYS)
    field_map = {}
    for row in rows:
        field_map.setdefault(str(row.ticket_id), {})[row.field_key] = row.text_value
    return field_map


def _get_client_receivable_amount(client: Client) -> Decimal:
    """客户应收欠款。

    S115 审计#13：原实现用「订单口径」（销售订单总额 − 收款），与
    AR/AP 子账（出入库口径，含退货贷项/预收核销/期初核销）对不上，
    首页与子账两个数字互相矛盾。现直接复用子账权威口径
    partner_summaries(direction='receivable').arrears_amount。
    """
    from core.erp.arap_service import partner_summaries

    rows = partner_summaries(direction='receivable', partner_id=str(client.id))
    return rows[0]['arrears_amount'] if rows else Decimal('0')


def _get_supplier_payable_amount(supplier: Supplier) -> Decimal:
    """供应商应付欠款（对齐 AR/AP 子账口径，同上）。"""
    from core.erp.arap_service import partner_summaries

    rows = partner_summaries(direction='payable', partner_id=str(supplier.id))
    return rows[0]['arrears_amount'] if rows else Decimal('0')


@router.get("/erp/dashboard/overview", response=DashboardOverviewSchema, summary="ERP 首页经营总览")
def get_dashboard_overview(request):
    today = _today()

    today_sales = SalesOrder.objects.filter(order_date=today, status__in=BUSINESS_ACTIVE_STATUSES).aggregate(
        amount=Coalesce(Sum("total_amount"), Value(0, output_field=DecimalField(max_digits=12, decimal_places=2))),
    )
    today_purchase = PurchaseOrder.objects.filter(order_date=today, status__in=BUSINESS_ACTIVE_STATUSES).aggregate(
        amount=Coalesce(Sum("total_amount"), Value(0, output_field=DecimalField(max_digits=12, decimal_places=2))),
    )
    today_receipt = Receipt.objects.filter(receipt_date=today, status="completed").aggregate(
        amount=Coalesce(Sum("received_amount"), Value(0, output_field=DecimalField(max_digits=12, decimal_places=2)))
    )
    today_payment = Payment.objects.filter(payment_date=today, status="completed").aggregate(
        amount=Coalesce(Sum("paid_amount"), Value(0, output_field=DecimalField(max_digits=12, decimal_places=2)))
    )

    inventory_summary = Inventory.objects.aggregate(
        inventory_amount=Coalesce(
            Sum(
                ExpressionWrapper(
                    F("total_quantity") * F("unit_cost"),
                    output_field=DecimalField(max_digits=16, decimal_places=2),
                )
            ),
            Value(0, output_field=DecimalField(max_digits=16, decimal_places=2)),
        ),
        inventory_quantity=Coalesce(
            Sum("total_quantity"),
            Value(0, output_field=DecimalField(max_digits=14, decimal_places=4)),
        ),
    )

    receivable_amount = sum((_get_client_receivable_amount(client) for client in Client.objects.all()), Decimal("0"))
    payable_amount = sum((_get_supplier_payable_amount(supplier) for supplier in Supplier.objects.all()), Decimal("0"))

    username = request.auth.username if hasattr(request, "auth") else ""
    todo_count = TicketApprovalRecord.objects.filter(
        approver=username,
        status=TicketApprovalRecord.APPROVAL_STATUS_PENDING,
    ).count()

    return {
        "today_sales_amount": today_sales["amount"] or Decimal("0"),
        "today_purchase_amount": today_purchase["amount"] or Decimal("0"),
        "today_receipt_amount": today_receipt["amount"] or Decimal("0"),
        "today_payment_amount": today_payment["amount"] or Decimal("0"),
        "inventory_amount": inventory_summary["inventory_amount"] or Decimal("0"),
        "inventory_quantity": inventory_summary["inventory_quantity"] or 0,
        "receivable_amount": receivable_amount,
        "payable_amount": payable_amount,
        "todo_count": todo_count,
        "sales_order_count": SalesOrder.objects.filter(order_date=today, status__in=BUSINESS_ACTIVE_STATUSES).count(),
        "purchase_order_count": PurchaseOrder.objects.filter(order_date=today, status__in=BUSINESS_ACTIVE_STATUSES).count(),
    }


@router.get("/erp/dashboard/warnings", response=DashboardWarningsSchema, summary="ERP 首页风险预警")
def get_dashboard_warnings(request):
    today = _today()
    soon_date = today + timedelta(days=30)
    stale_date = today - timedelta(days=90)
    stale_cutoff = datetime.combine(stale_date, time.max)

    shortage_base = Inventory.objects.select_related("goods", "warehouse").filter(
        goods__enable_inventory_warning=True,
        goods__inventory_lower_limit__isnull=False,
        total_quantity__lt=F("goods__inventory_lower_limit"),
    ).order_by("total_quantity")
    overstock_base = Inventory.objects.select_related("goods", "warehouse").filter(
        goods__enable_inventory_warning=True,
        goods__inventory_upper_limit__isnull=False,
        total_quantity__gt=F("goods__inventory_upper_limit"),
    ).order_by("-total_quantity")
    expiring_base = Batch.objects.select_related("goods", "warehouse").filter(
        remain_quantity__gt=0,
        expiration_date__isnull=False,
        expiration_date__gte=today,
        expiration_date__lte=soon_date,
    ).order_by("expiration_date")
    stale_base = (
        Batch.objects.select_related("goods", "warehouse")
        .filter(remain_quantity__gt=0)
        .annotate(
            last_flow_at=Coalesce(
                Max("stock_flows__flow_date"),
                F("create_time"),
                output_field=DateTimeField(),
            )
        )
        .filter(last_flow_at__lte=stale_cutoff)
        .order_by("last_flow_at")
    )

    shortage_count = shortage_base.count()
    overstock_count = overstock_base.count()
    expiring_count = expiring_base.count()
    stale_count = stale_base.count()

    shortage_qs = shortage_base[:5]
    overstock_qs = overstock_base[:5]
    expiring_qs = expiring_base[:5]
    stale_qs = stale_base[:5]

    client_count = sum(1 for client in Client.objects.all() if _get_client_receivable_amount(client) > 0)
    supplier_count = sum(1 for supplier in Supplier.objects.all() if _get_supplier_payable_amount(supplier) > 0)

    cards = [
        DashboardWarningCardSchema(key="shortage", title="库存不足", count=shortage_count, description="低于库存下限的商品"),
        DashboardWarningCardSchema(key="overstock", title="库存超储", count=overstock_count, description="超过库存上限的商品"),
        DashboardWarningCardSchema(key="expiring", title="临期批次", count=expiring_count, description="30 天内临期批次"),
        DashboardWarningCardSchema(key="stale", title="呆滞库存", count=stale_count, description="90 天未流转的批次"),
        DashboardWarningCardSchema(key="receivable", title="待收客户", count=client_count, description="仍有应收余额的客户"),
        DashboardWarningCardSchema(key="payable", title="待付供应商", count=supplier_count, description="仍有应付余额的供应商"),
    ]

    items = []
    for inventory in shortage_qs:
        items.append(
            DashboardWarningItemSchema(
                key="shortage",
                title="库存不足",
                business_number=inventory.goods.number,
                business_name=inventory.goods.name,
                secondary_text=inventory.warehouse.name,
                value=f"{inventory.total_quantity:.2f}",
            )
        )
    for inventory in overstock_qs:
        items.append(
            DashboardWarningItemSchema(
                key="overstock",
                title="库存超储",
                business_number=inventory.goods.number,
                business_name=inventory.goods.name,
                secondary_text=inventory.warehouse.name,
                value=f"{inventory.total_quantity:.2f}",
            )
        )
    for batch in expiring_qs:
        items.append(
            DashboardWarningItemSchema(
                key="expiring",
                title="临期批次",
                business_number=batch.number,
                business_name=batch.goods.name,
                secondary_text=batch.expiration_date.isoformat() if batch.expiration_date else "",
                value=f"{batch.remain_quantity:.2f}",
            )
        )
    for batch in stale_qs:
        last_flow_at = getattr(batch, "last_flow_at", None)
        reference_date = last_flow_at.date() if last_flow_at else today
        stale_days = (today - reference_date).days
        items.append(
            DashboardWarningItemSchema(
                key="stale",
                title="呆滞库存",
                business_number=batch.number,
                business_name=batch.goods.name,
                secondary_text=f"{batch.warehouse.name} / {stale_days} 天未流转",
                value=f"{batch.remain_quantity:.2f}",
            )
        )

    return {
        "cards": cards,
        "items": items[:12],
    }


@router.get(
    "/erp/dashboard/warning-details",
    response=List[DashboardWarningDetailSchema],
    summary="ERP 风险预警明细",
)
@paginate(MyPagination)
def get_dashboard_warning_details(
    request,
    key: str = Query("all", description="预警类型: all/shortage/overstock/expiring/stale"),
):
    today = _today()
    soon_date = today + timedelta(days=30)
    stale_date = today - timedelta(days=90)
    stale_cutoff = datetime.combine(stale_date, time.max)

    items: list[DashboardWarningDetailSchema] = []

    if key in ("all", "shortage"):
        shortage_rows = Inventory.objects.select_related("goods", "warehouse").filter(
            goods__enable_inventory_warning=True,
            goods__inventory_lower_limit__isnull=False,
            total_quantity__lt=F("goods__inventory_lower_limit"),
        ).order_by("total_quantity")
        for inventory in shortage_rows:
            items.append(
                DashboardWarningDetailSchema(
                    key="shortage",
                    title="库存不足",
                    business_number=inventory.goods.number,
                    business_name=inventory.goods.name,
                    warehouse_name=inventory.warehouse.name,
                    secondary_text="低于库存下限",
                    value=f"{inventory.total_quantity:.2f}",
                    threshold=f"{float(inventory.goods.inventory_lower_limit or 0):.2f}",
                    status_text="需补货",
                )
            )

    if key in ("all", "overstock"):
        overstock_rows = Inventory.objects.select_related("goods", "warehouse").filter(
            goods__enable_inventory_warning=True,
            goods__inventory_upper_limit__isnull=False,
            total_quantity__gt=F("goods__inventory_upper_limit"),
        ).order_by("-total_quantity")
        for inventory in overstock_rows:
            items.append(
                DashboardWarningDetailSchema(
                    key="overstock",
                    title="库存超储",
                    business_number=inventory.goods.number,
                    business_name=inventory.goods.name,
                    warehouse_name=inventory.warehouse.name,
                    secondary_text="超过库存上限",
                    value=f"{inventory.total_quantity:.2f}",
                    threshold=f"{float(inventory.goods.inventory_upper_limit or 0):.2f}",
                    status_text="需去化",
                )
            )

    if key in ("all", "expiring"):
        expiring_rows = Batch.objects.select_related("goods", "warehouse").filter(
            remain_quantity__gt=0,
            expiration_date__isnull=False,
            expiration_date__gte=today,
            expiration_date__lte=soon_date,
        ).order_by("expiration_date")
        for batch in expiring_rows:
            days_until_expiration = (batch.expiration_date - today).days if batch.expiration_date else None
            items.append(
                DashboardWarningDetailSchema(
                    key="expiring",
                    title="临期批次",
                    business_number=batch.number,
                    business_name=batch.goods.name,
                    warehouse_name=batch.warehouse.name,
                    secondary_text=f"{days_until_expiration} 天后到期" if days_until_expiration is not None else None,
                    value=f"{batch.remain_quantity:.2f}",
                    threshold=batch.expiration_date.isoformat() if batch.expiration_date else None,
                    status_text="需优先出库",
                )
            )

    if key in ("all", "stale"):
        stale_rows = (
            Batch.objects.select_related("goods", "warehouse")
            .filter(remain_quantity__gt=0)
            .annotate(
                last_flow_at=Coalesce(
                    Max("stock_flows__flow_date"),
                    F("create_time"),
                    output_field=DateTimeField(),
                )
            )
            .filter(last_flow_at__lte=stale_cutoff)
            .order_by("last_flow_at")
        )
        for batch in stale_rows:
            last_flow_at = getattr(batch, "last_flow_at", None)
            reference_date = last_flow_at.date() if last_flow_at else today
            stale_days = (today - reference_date).days
            items.append(
                DashboardWarningDetailSchema(
                    key="stale",
                    title="呆滞库存",
                    business_number=batch.number,
                    business_name=batch.goods.name,
                    warehouse_name=batch.warehouse.name,
                    secondary_text=f"{stale_days} 天未流转",
                    value=f"{batch.remain_quantity:.2f}",
                    threshold=reference_date.isoformat(),
                    status_text="需盘活",
                )
            )

    sort_order = {"shortage": 0, "overstock": 1, "expiring": 2, "stale": 3}
    items.sort(key=lambda item: (sort_order.get(item.key, 99), item.business_name, item.business_number or ""))
    return items


@router.get("/erp/dashboard/todos", response=DashboardTodosSchema, summary="ERP 首页待办列表")
def get_dashboard_todos(request, limit: int = Query(8)):
    username = request.auth.username if hasattr(request, "auth") else ""
    records = list(
        TicketApprovalRecord.objects.select_related("ticket")
        .filter(approver=username, status=TicketApprovalRecord.APPROVAL_STATUS_PENDING)
        .order_by("-sys_create_datetime")[: max(1, min(limit, 20))]
    )
    ticket_map = {str(record.ticket_id): record.ticket for record in records if record.ticket}
    field_map = _get_ticket_field_map(list(ticket_map.keys()))
    workflow_map = {
        str(item.id): item.name
        for item in Workflow.objects.filter(id__in=[ticket.workflow_id for ticket in ticket_map.values()])
    }
    state_map = {
        str(item.id): item.name
        for item in State.objects.filter(id__in=[ticket.state_id for ticket in ticket_map.values()])
    }

    items = []
    for record in records:
        ticket = record.ticket
        fields = field_map.get(str(ticket.id), {})
        items.append(
            DashboardTodoItemSchema(
                ticket_id=str(ticket.id),
                title=ticket.title,
                workflow_name=workflow_map.get(ticket.workflow_id, ""),
                state_name=state_map.get(ticket.state_id, ""),
                business_type=fields.get("business_type"),
                business_id=fields.get("business_id"),
                business_number=fields.get("business_number"),
                business_status=fields.get("business_status"),
                applicant=ticket.relation.split(",")[0] if ticket.relation else "",
                created_at=ticket.sys_create_datetime,
            )
        )
    return {"items": items}


@router.get("/erp/dashboard/trends", response=DashboardTrendsSchema, summary="ERP 首页趋势图")
def get_dashboard_trends(request, days: int = Query(30)):
    window = max(7, min(days, 90))
    today = _today()
    start_date = today - timedelta(days=window - 1)

    sales_map = {
        row["order_date"]: row["amount"]
        for row in SalesOrder.objects.filter(order_date__gte=start_date, order_date__lte=today, status__in=BUSINESS_ACTIVE_STATUSES)
        .values("order_date")
        .annotate(amount=Coalesce(Sum("total_amount"), Value(0, output_field=DecimalField(max_digits=12, decimal_places=2))))
    }
    purchase_map = {
        row["order_date"]: row["amount"]
        for row in PurchaseOrder.objects.filter(order_date__gte=start_date, order_date__lte=today, status__in=BUSINESS_ACTIVE_STATUSES)
        .values("order_date")
        .annotate(amount=Coalesce(Sum("total_amount"), Value(0, output_field=DecimalField(max_digits=12, decimal_places=2))))
    }
    receipt_map = {
        row["receipt_date"]: row["amount"]
        for row in Receipt.objects.filter(receipt_date__gte=start_date, receipt_date__lte=today, status="completed")
        .values("receipt_date")
        .annotate(amount=Coalesce(Sum("received_amount"), Value(0, output_field=DecimalField(max_digits=12, decimal_places=2))))
    }
    payment_map = {
        row["payment_date"]: row["amount"]
        for row in Payment.objects.filter(payment_date__gte=start_date, payment_date__lte=today, status="completed")
        .values("payment_date")
        .annotate(amount=Coalesce(Sum("paid_amount"), Value(0, output_field=DecimalField(max_digits=12, decimal_places=2))))
    }

    points = []
    for offset in range(window):
        point_date = start_date + timedelta(days=offset)
        points.append(
            DashboardTrendPointSchema(
                date=point_date,
                sales_amount=sales_map.get(point_date, Decimal("0")),
                purchase_amount=purchase_map.get(point_date, Decimal("0")),
                receipt_amount=receipt_map.get(point_date, Decimal("0")),
                payment_amount=payment_map.get(point_date, Decimal("0")),
            )
        )
    return {"days": window, "points": points}


@router.get("/erp/dashboard/rankings", response=DashboardRankingsSchema, summary="ERP 首页排行")
def get_dashboard_rankings(request, limit: int = Query(5)):
    from core.erp.sales_model import SalesOrderItem

    size = max(3, min(limit, 10))

    goods_rows = (
        SalesOrderItem.objects.filter(sales_order__status__in=BUSINESS_ACTIVE_STATUSES).values("goods__name")
        .annotate(
            amount=Coalesce(Sum("total_amount"), Value(0, output_field=DecimalField(max_digits=12, decimal_places=2))),
            quantity=Coalesce(
                Sum("quantity"),
                Value(0, output_field=DecimalField(max_digits=14, decimal_places=4)),
            ),
        )
        .order_by("-amount")[:size]
    )
    client_rows = (
        SalesOrder.objects.filter(status__in=BUSINESS_ACTIVE_STATUSES).values("client__name")
        .annotate(amount=Coalesce(Sum("total_amount"), Value(0, output_field=DecimalField(max_digits=12, decimal_places=2))))
        .order_by("-amount")[:size]
    )
    supplier_rows = (
        PurchaseOrder.objects.filter(status__in=BUSINESS_ACTIVE_STATUSES).values("supplier__name")
        .annotate(amount=Coalesce(Sum("total_amount"), Value(0, output_field=DecimalField(max_digits=12, decimal_places=2))))
        .order_by("-amount")[:size]
    )

    return {
        "top_goods": [
            DashboardRankingItemSchema(label=row["goods__name"] or "-", amount=row["amount"], quantity=row["quantity"] or 0)
            for row in goods_rows
        ],
        "top_clients": [
            DashboardRankingItemSchema(label=row["client__name"] or "-", amount=row["amount"], quantity=0)
            for row in client_rows
        ],
        "top_suppliers": [
            DashboardRankingItemSchema(label=row["supplier__name"] or "-", amount=row["amount"], quantity=0)
            for row in supplier_rows
        ],
    }


@router.get("/erp/doc-chain/{order_type}/{order_id}", summary="端到端单据链路时间线（S121c/审计#06）")
def get_doc_chain(request, order_type: str, order_id: str):
    from core.erp.doc_chain_service import build_doc_chain

    return build_doc_chain(order_type, order_id)
