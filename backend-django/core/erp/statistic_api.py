#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Author: zq
@Time: 2025-01-01
@File: statistic_api.py
@Desc: ERP???? API - ???????????????????????????
"""
"""
ERP???? API
"""
import logging
from typing import List, Optional, Dict
from datetime import date, datetime
from decimal import Decimal

from ninja import Router, Query
from ninja.pagination import paginate
from django.db.models import (
    Count, Sum, Avg, Min, Max, F, Q, Value,
    DecimalField, Case, When
)
from django.db.models.functions import Coalesce

QTY_FIELD = DecimalField(max_digits=18, decimal_places=4)
AMT_FIELD = DecimalField(max_digits=18, decimal_places=2)


def _sum_qty(field: str = 'quantity'):
    """数量字段是 Decimal，不能和 Float 混用。"""
    return Coalesce(
        Sum(field),
        Value(Decimal('0'), output_field=QTY_FIELD),
        output_field=QTY_FIELD,
    )


def _sum_amt(field: str = 'total_amount'):
    return Coalesce(
        Sum(field),
        Value(Decimal('0'), output_field=AMT_FIELD),
        output_field=AMT_FIELD,
    )
from django.shortcuts import get_object_or_404

from common.fu_crud import retrieve
from common.fu_pagination import MyPagination
from common.fu_schema import response_success

from core.erp.statistic_schema import (
    # ????
    SalesReportStatisticsSchema, SalesReportDetailSchema, SalesReportGoodsSummarySchema, SalesReportFilters,
    # ????
    PurchaseReportStatisticsSchema, PurchaseReportDetailSchema, PurchaseReportGoodsSummarySchema, PurchaseReportFilters,
    # ????
    StockReportSchema, StockReportFilters,
    # ????
    FinanceStatisticsSchema, ReceiptRecordSchema, PaymentRecordSchema, FinanceStatisticsFilters,
    # ????
    BatchReportSchema, BatchReportFilters,
    # ????
    GrossMarginStatisticsSchema, GrossMarginDetailSchema, GrossMarginGoodsSummarySchema, GrossMarginFilters,
    AgingFilters, AgingPartnerSchema, AgingSummarySchema,
    AgingDetailFilters, AgingDocumentSchema,
)

logger = logging.getLogger(__name__)
router = Router()


# ==================== ???? API ====================

@router.get("/report/sales/statistics", response=SalesReportStatisticsSchema, summary="????????")
def get_sales_report_statistics(request, filters: SalesReportFilters = Query(...)):
    """
    ????????
    - sales_count: ?????????
    - sales_quantity: ????
    - sales_amount: ????
    """
    from core.erp.sales_model import SalesOrderItem

    queryset = SalesOrderItem.objects.all()

    # ????
    if filters.start_date:
        queryset = queryset.filter(sales_order__order_date__gte=filters.start_date)
    if filters.end_date:
        queryset = queryset.filter(sales_order__order_date__lte=filters.end_date)
    # ????
    if filters.category_id:
        queryset = queryset.filter(goods__category_id=filters.category_id)

    # ????
    result = queryset.aggregate(
        sales_count=Count('sales_order', distinct=True),
        sales_quantity=_sum_qty(),
        sales_amount=_sum_amt(),
    )

    return {
        'sales_count': result['sales_count'] or 0,
        'sales_quantity': result['sales_quantity'] or 0,
        'sales_amount': result['sales_amount'] or Decimal('0'),
    }


@router.get("/report/sales/details", response=List[SalesReportDetailSchema], summary="????????")
@paginate(MyPagination)
def get_sales_report_details(request, filters: SalesReportFilters = Query(...)):
    """??????????"""
    from core.erp.sales_model import SalesOrderItem

    queryset = SalesOrderItem.objects.all()

    # ????
    if filters.start_date:
        queryset = queryset.filter(sales_order__order_date__gte=filters.start_date)
    if filters.end_date:
        queryset = queryset.filter(sales_order__order_date__lte=filters.end_date)
    # ????
    if filters.category_id:
        queryset = queryset.filter(goods__category_id=filters.category_id)

    # ??????
    return queryset.values('id', 'quantity', 'price').annotate(
        order_number=F('sales_order__number'),
        order_date=F('sales_order__order_date'),
        goods_number=F('goods__number'),
        goods_name=F('goods__name'),
        goods_spec=F('goods__spec'),
        category_name=F('goods__category__name'),
        unit_name=F('unit__name'),
        amount=F('total_amount'),
        client_name=F('sales_order__client__name'),
        warehouse_name=F('sales_order__warehouse__name'),
        creator_name=F('sys_creator__name'),
        create_time=F('sys_create_datetime'),
    ).order_by('-order_date', '-create_time')


@router.get("/report/sales/by-goods", response=List[SalesReportGoodsSummarySchema], summary="????????")
@paginate(MyPagination)
def get_sales_report_by_goods(request, filters: SalesReportFilters = Query(...)):
    """????????????"""
    from core.erp.sales_model import SalesOrderItem

    queryset = SalesOrderItem.objects.all()

    # ????
    if filters.start_date:
        queryset = queryset.filter(sales_order__order_date__gte=filters.start_date)
    if filters.end_date:
        queryset = queryset.filter(sales_order__order_date__lte=filters.end_date)
    # ????
    if filters.category_id:
        queryset = queryset.filter(goods__category_id=filters.category_id)

    # ???????
    result = queryset.values(
        goods_number=F('goods__number'),
        goods_name=F('goods__name'),
        goods_spec=F('goods__spec'),
        category_name=F('goods__category__name'),
        unit_name=F('unit__name'),
    ).annotate(
        total_quantity=_sum_qty(),
        total_amount=_sum_amt(),
        min_price=Min('price'),
        avg_price=Avg('price'),
        max_price=Max('price'),
    ).order_by('-total_amount')

    return result


# ==================== ???? API ====================

@router.get("/report/purchase/statistics", response=PurchaseReportStatisticsSchema, summary="????????")
def get_purchase_report_statistics(request, filters: PurchaseReportFilters = Query(...)):
    """
    ????????
    - purchase_count: ?????????
    - purchase_quantity: ????
    - purchase_amount: ????
    """
    from core.erp.purchase_model import PurchaseOrderItem

    queryset = PurchaseOrderItem.objects.all()

    # ????
    if filters.start_date:
        queryset = queryset.filter(purchase_order__order_date__gte=filters.start_date)
    if filters.end_date:
        queryset = queryset.filter(purchase_order__order_date__lte=filters.end_date)
    # ????
    if filters.category_id:
        queryset = queryset.filter(goods__category_id=filters.category_id)

    # ????
    result = queryset.aggregate(
        purchase_count=Count('purchase_order', distinct=True),
        purchase_quantity=_sum_qty(),
        purchase_amount=_sum_amt(),
    )

    return {
        'purchase_count': result['purchase_count'] or 0,
        'purchase_quantity': result['purchase_quantity'] or 0,
        'purchase_amount': result['purchase_amount'] or Decimal('0'),
    }


@router.get("/report/purchase/details", response=List[PurchaseReportDetailSchema], summary="????????")
@paginate(MyPagination)
def get_purchase_report_details(request, filters: PurchaseReportFilters = Query(...)):
    """??????????"""
    from core.erp.purchase_model import PurchaseOrderItem

    queryset = PurchaseOrderItem.objects.all()

    # ????
    if filters.start_date:
        queryset = queryset.filter(purchase_order__order_date__gte=filters.start_date)
    if filters.end_date:
        queryset = queryset.filter(purchase_order__order_date__lte=filters.end_date)
    # ????
    if filters.category_id:
        queryset = queryset.filter(goods__category_id=filters.category_id)

    # ??????
    return queryset.values('id', 'quantity', 'price').annotate(
        order_number=F('purchase_order__number'),
        order_date=F('purchase_order__order_date'),
        goods_number=F('goods__number'),
        goods_name=F('goods__name'),
        goods_spec=F('goods__spec'),
        category_name=F('goods__category__name'),
        unit_name=F('unit__name'),
        amount=F('total_amount'),
        supplier_name=F('purchase_order__supplier__name'),
        warehouse_name=F('purchase_order__warehouse__name'),
        creator_name=F('sys_creator__name'),
        create_time=F('sys_create_datetime'),
    ).order_by('-order_date', '-create_time')


@router.get("/report/purchase/by-goods", response=List[PurchaseReportGoodsSummarySchema], summary="????????")
@paginate(MyPagination)
def get_purchase_report_by_goods(request, filters: PurchaseReportFilters = Query(...)):
    """????????????"""
    from core.erp.purchase_model import PurchaseOrderItem

    queryset = PurchaseOrderItem.objects.all()

    # ????
    if filters.start_date:
        queryset = queryset.filter(purchase_order__order_date__gte=filters.start_date)
    if filters.end_date:
        queryset = queryset.filter(purchase_order__order_date__lte=filters.end_date)
    # ????
    if filters.category_id:
        queryset = queryset.filter(goods__category_id=filters.category_id)

    # ???????
    result = queryset.values(
        goods_number=F('goods__number'),
        goods_name=F('goods__name'),
        goods_spec=F('goods__spec'),
        category_name=F('goods__category__name'),
        unit_name=F('unit__name'),
    ).annotate(
        total_quantity=_sum_qty(),
        total_amount=_sum_amt(),
        min_price=Min('price'),
        avg_price=Avg('price'),
        max_price=Max('price'),
    ).order_by('-total_amount')

    return result


# ==================== ???? API ====================

@router.get("/report/stock", response=List[StockReportSchema], summary="??????")
@paginate(MyPagination)
def get_stock_report(request, filters: StockReportFilters = Query(...)):
    """????????"""
    from core.erp.goods_model import Inventory

    queryset = Inventory.objects.all()

    # ????
    if filters.warehouse_id:
        queryset = queryset.filter(warehouse_id=filters.warehouse_id)
    # ????
    if filters.goods_id:
        queryset = queryset.filter(goods_id=filters.goods_id)
    # ??????
    if filters.has_stock is not None:
        queryset = queryset.filter(has_stock=filters.has_stock)

    return queryset.values('id', 'has_stock').annotate(
        warehouse_name=F('warehouse__name'),
        goods_number=F('goods__number'),
        goods_name=F('goods__name'),
        goods_spec=F('goods__spec'),
        category_name=F('goods__category__name'),
        unit_name=F('goods__unit__name'),
        quantity=F('total_quantity'),
    ).order_by('warehouse__name', 'goods__name')


# ==================== ???? API ====================

@router.get("/report/finance/statistics", response=FinanceStatisticsSchema, summary="??????")
def get_finance_statistics(request, filters: FinanceStatisticsFilters = Query(...)):
    """
    ??????
    - sales_amount: ?????
    - purchase_amount: ?????
    - received_amount: ????
    - paid_amount: ????
    """
    from core.erp.sales_model import SalesOrder, SalesOut
    from core.erp.purchase_model import PurchaseOrder, PurchaseIn

    # ????????????????
    sales_queryset = SalesOrder.objects.all()
    if filters.start_date:
        sales_queryset = sales_queryset.filter(order_date__gte=filters.start_date)
    if filters.end_date:
        sales_queryset = sales_queryset.filter(order_date__lte=filters.end_date)
    sales_amount = sales_queryset.aggregate(
        total=Coalesce(Sum('total_amount'), Value(0, output_field=DecimalField()))
    )['total'] or Decimal('0')

    # ????????????????
    purchase_queryset = PurchaseOrder.objects.all()
    if filters.start_date:
        purchase_queryset = purchase_queryset.filter(order_date__gte=filters.start_date)
    if filters.end_date:
        purchase_queryset = purchase_queryset.filter(order_date__lte=filters.end_date)
    purchase_amount = purchase_queryset.aggregate(
        total=Coalesce(Sum('total_amount'), Value(0, output_field=DecimalField()))
    )['total'] or Decimal('0')

    # ???????????????
    received_queryset = SalesOut.objects.all()
    if filters.start_date:
        received_queryset = received_queryset.filter(out_date__gte=filters.start_date)
    if filters.end_date:
        received_queryset = received_queryset.filter(out_date__lte=filters.end_date)
    received_amount = received_queryset.aggregate(
        total=Coalesce(Sum('received_amount'), Value(0, output_field=DecimalField()))
    )['total'] or Decimal('0')

    # ???????????????
    paid_queryset = PurchaseIn.objects.all()
    if filters.start_date:
        paid_queryset = paid_queryset.filter(in_date__gte=filters.start_date)
    if filters.end_date:
        paid_queryset = paid_queryset.filter(in_date__lte=filters.end_date)
    paid_amount = paid_queryset.aggregate(
        total=Coalesce(Sum('paid_amount'), Value(0, output_field=DecimalField()))
    )['total'] or Decimal('0')

    return {
        'sales_amount': sales_amount,
        'purchase_amount': purchase_amount,
        'received_amount': received_amount,
        'paid_amount': paid_amount,
    }


@router.get("/report/finance/receipts", response=List[ReceiptRecordSchema], summary="????????")
@paginate(MyPagination)
def get_receipt_records(request, filters: FinanceStatisticsFilters = Query(...)):
    """??????????"""
    from core.erp.finance_model import Receipt

    queryset = Receipt.objects.all()

    # ????
    if filters.start_date:
        queryset = queryset.filter(receipt_date__gte=filters.start_date)
    if filters.end_date:
        queryset = queryset.filter(receipt_date__lte=filters.end_date)

    # ??????
    queryset = queryset.select_related('client', 'sys_creator').order_by('-receipt_date')

    return queryset


@router.get("/report/finance/payments", response=List[PaymentRecordSchema], summary="????????")
@paginate(MyPagination)
def get_payment_records(request, filters: FinanceStatisticsFilters = Query(...)):
    """??????????"""
    from core.erp.finance_model import Payment

    queryset = Payment.objects.all()

    # ????
    if filters.start_date:
        queryset = queryset.filter(payment_date__gte=filters.start_date)
    if filters.end_date:
        queryset = queryset.filter(payment_date__lte=filters.end_date)

    # ??????
    queryset = queryset.select_related('supplier', 'sys_creator').order_by('-payment_date')

    return queryset


# ==================== ???? API ====================

@router.get("/report/batch", response=List[BatchReportSchema], summary="??????")
@paginate(MyPagination)
def get_batch_report(request, filters: BatchReportFilters = Query(...)):
    """????????"""
    from core.erp.goods_model import Batch

    queryset = Batch.objects.all()

    # ????
    if filters.warehouse_id:
        queryset = queryset.filter(warehouse_id=filters.warehouse_id)
    # ????
    if filters.goods_id:
        queryset = queryset.filter(goods_id=filters.goods_id)
    # ??????
    if filters.has_stock is not None:
        queryset = queryset.filter(has_stock=filters.has_stock)
    # ????
    if filters.status:
        today = date.today()
        if filters.status == 'expired':
            queryset = queryset.filter(expiration_date__lt=today)
        elif filters.status == 'frozen':
            queryset = queryset.filter(
                has_stock=False
            ).filter(
                Q(expiration_date__isnull=True) | Q(expiration_date__gte=today)
            )
        elif filters.status == 'active':
            queryset = queryset.filter(
                has_stock=True
            ).filter(
                Q(expiration_date__isnull=True) | Q(expiration_date__gte=today)
            )
        else:
            queryset = queryset.none()

    # ??????
    queryset = queryset.select_related(
        'goods', 'warehouse'
    ).order_by('-production_date', 'number')

    return queryset


# ==================== 毛利报表 API ====================

def _gross_margin_queryset(filters: GrossMarginFilters):
    from core.erp.sales_model import SalesOutItem

    queryset = SalesOutItem.objects.filter(
        sales_out__status__in=['approved', 'completed'],
        sales_out__is_deleted=False,
        is_deleted=False,
    )
    if filters.start_date:
        queryset = queryset.filter(sales_out__out_date__gte=filters.start_date)
    if filters.end_date:
        queryset = queryset.filter(sales_out__out_date__lte=filters.end_date)
    if filters.category_id:
        queryset = queryset.filter(goods__category_id=filters.category_id)
    if filters.client_id:
        queryset = queryset.filter(sales_out__client_id=filters.client_id)
    if filters.warehouse_id:
        queryset = queryset.filter(sales_out__warehouse_id=filters.warehouse_id)
    return queryset.select_related(
        'goods', 'goods__category', 'unit', 'sales_out', 'sales_out__client', 'sales_out__warehouse'
    )


def _margin_rate(sales_amount: Decimal, cost_amount: Decimal) -> float:
    if not sales_amount:
        return 0.0
    return float(((sales_amount - cost_amount) / sales_amount * Decimal('100')).quantize(Decimal('0.01')))


def _build_margin_detail_row(item) -> dict:
    qty = Decimal(str(item.quantity or 0))
    sales_amount = Decimal(str(item.total_amount or 0))
    unit_cost = Decimal(str(item.cost_price if item.cost_price is not None else 0))
    cost_amount = unit_cost * qty
    gross_profit = sales_amount - cost_amount
    return {
        'id': str(item.id),
        'order_number': item.sales_out.number if item.sales_out else '',
        'out_date': item.sales_out.out_date if item.sales_out else date.today(),
        'goods_number': item.goods.number if item.goods else None,
        'goods_name': item.goods.name if item.goods else None,
        'client_name': item.sales_out.client.name if item.sales_out and item.sales_out.client else None,
        'warehouse_name': item.sales_out.warehouse.name if item.sales_out and item.sales_out.warehouse else None,
        'quantity': float(qty),
        'sell_price': Decimal(str(item.price or 0)),
        'cost_price': unit_cost,
        'sales_amount': sales_amount,
        'cost_amount': cost_amount,
        'gross_profit': gross_profit,
        'gross_margin_rate': _margin_rate(sales_amount, cost_amount),
    }


@router.get("/report/gross-margin/statistics", response=GrossMarginStatisticsSchema, summary="获取毛利统计")
def get_gross_margin_statistics(request, filters: GrossMarginFilters = Query(...)):
    from django.db.models import ExpressionWrapper

    queryset = _gross_margin_queryset(filters)
    sales_count = queryset.values('sales_out_id').distinct().count()
    # only + select_related 不能同时用；统计改走聚合，避免拉全量明细
    result = queryset.aggregate(
        sales_quantity=_sum_qty(),
        sales_amount=_sum_amt(),
        cost_amount=Coalesce(
            Sum(
                ExpressionWrapper(
                    Coalesce(
                        F('cost_price'),
                        Value(Decimal('0'), output_field=QTY_FIELD),
                    )
                    * F('quantity'),
                    output_field=AMT_FIELD,
                )
            ),
            Value(Decimal('0'), output_field=AMT_FIELD),
            output_field=AMT_FIELD,
        ),
    )
    sales_quantity = float(result['sales_quantity'] or 0)
    sales_amount = Decimal(str(result['sales_amount'] or 0))
    cost_amount = Decimal(str(result['cost_amount'] or 0))

    return {
        'sales_count': sales_count,
        'sales_quantity': sales_quantity,
        'sales_amount': sales_amount,
        'cost_amount': cost_amount,
        'gross_profit': sales_amount - cost_amount,
        'gross_margin_rate': _margin_rate(sales_amount, cost_amount),
    }


@router.get("/report/gross-margin/details", response=List[GrossMarginDetailSchema], summary="获取毛利明细")
@paginate(MyPagination)
def list_gross_margin_details(request, filters: GrossMarginFilters = Query(...)):
    items = _gross_margin_queryset(filters).order_by('-sales_out__out_date', '-sys_create_datetime')
    return [_build_margin_detail_row(item) for item in items]


@router.get("/report/gross-margin/by-goods", response=List[GrossMarginGoodsSummarySchema], summary="获取毛利按商品汇总")
@paginate(MyPagination)
def list_gross_margin_by_goods(request, filters: GrossMarginFilters = Query(...)):
    buckets: dict[str, dict] = {}
    for item in _gross_margin_queryset(filters):
        goods_id = str(item.goods_id)
        bucket = buckets.get(goods_id)
        if not bucket:
            bucket = {
                'goods_id': goods_id,
                'goods_number': item.goods.number if item.goods else None,
                'goods_name': item.goods.name if item.goods else None,
                'quantity': 0.0,
                'sales_amount': Decimal('0'),
                'cost_amount': Decimal('0'),
            }
            buckets[goods_id] = bucket
        qty = Decimal(str(item.quantity or 0))
        bucket['quantity'] += float(qty)
        bucket['sales_amount'] += Decimal(str(item.total_amount or 0))
        unit_cost = Decimal(str(item.cost_price if item.cost_price is not None else 0))
        bucket['cost_amount'] += unit_cost * qty

    rows = []
    for bucket in buckets.values():
        sales_amount = bucket['sales_amount']
        cost_amount = bucket['cost_amount']
        rows.append({
            **bucket,
            'gross_profit': sales_amount - cost_amount,
            'gross_margin_rate': _margin_rate(sales_amount, cost_amount),
        })
    rows.sort(key=lambda x: x['gross_profit'], reverse=True)
    return rows


# ==================== 账龄分析 API ====================

_OPEN_DOC_STATUSES = ('approved', 'processing', 'completed')


def _bucket_key(age_days: int) -> str:
    # 与坏账计提共用同一套分档口径，避免两处漂移
    from core.erp.bad_debt_service import aging_bucket_key

    return aging_bucket_key(age_days)


def _summarize_aging(rows: list[dict]) -> dict:
    summary = {
        'partner_count': len(rows),
        'opening_amount': Decimal('0'),
        'within_30': Decimal('0'),
        'within_60': Decimal('0'),
        'within_90': Decimal('0'),
        'over_90': Decimal('0'),
        'advance_amount': Decimal('0'),
        'total_amount': Decimal('0'),
        'net_amount': Decimal('0'),
    }
    for row in rows:
        for key in (
            'opening_amount',
            'within_30',
            'within_60',
            'within_90',
            'over_90',
            'advance_amount',
            'total_amount',
            'net_amount',
        ):
            summary[key] += Decimal(str(row.get(key) or 0))
    return summary


@router.get(
    "/report/aging/receivable",
    response=List[AgingPartnerSchema],
    summary="客户应收账龄",
)
def get_receivable_aging(request, filters: AgingFilters = Query(...)):
    """贸易一体：出库未收 + 期初未核；预收单独列。"""
    from core.erp.arap_service import aging_partner_rows

    return aging_partner_rows(
        direction='receivable',
        as_of=filters.as_of_date,
        partner_id=filters.partner_id,
        only_with_balance=filters.only_with_balance,
        user=request.auth,
    )


def _export_aging(request, direction: str, filters: AgingFilters):
    """S53：账龄导出。与列表同口径（同 filters、同 aging_partner_rows）。"""
    from core.erp.arap_service import aging_partner_rows
    from core.erp.csv_export import csv_response
    from core.erp.export_rows import aging_export

    rows = aging_partner_rows(
        direction=direction,
        as_of=filters.as_of_date,
        partner_id=filters.partner_id,
        only_with_balance=filters.only_with_balance,
        user=request.auth,
    )
    header, cells = aging_export(rows)
    return csv_response(f'aging-{direction}.csv', header, cells)


@router.get("/report/aging/receivable/export", summary="客户应收账龄导出 CSV")
def export_receivable_aging(request, filters: AgingFilters = Query(...)):
    return _export_aging(request, 'receivable', filters)


@router.get("/report/aging/payable/export", summary="供应商应付账龄导出 CSV")
def export_payable_aging(request, filters: AgingFilters = Query(...)):
    return _export_aging(request, 'payable', filters)


@router.get("/report/aging/overdue-preview", summary="应收应付逾期预警预览")
def preview_arap_overdue(request, days: int = 30):
    """S43：预览「逾期预警」将要推送的文案与收件人数，不实际发送。

    财务可以先确认口径（比如 30 天是否合适）再决定是否开启定时任务。
    """
    from core.erp.arap_overdue_notify_service import (
        build_message,
        overdue_summary,
        resolve_finance_recipients,
    )

    summary = overdue_summary(days=days)
    title, content = build_message(summary)
    return response_success(
        data={
            'title': title,
            'content': content,
            'recipient_count': len(resolve_finance_recipients()),
            'summary': summary,
        }
    )


@router.get(
    "/report/aging/receivable/summary",
    response=AgingSummarySchema,
    summary="客户应收账龄合计",
)
def get_receivable_aging_summary(request, filters: AgingFilters = Query(...)):
    return _summarize_aging(get_receivable_aging(request, filters))


@router.get(
    "/report/aging/payable",
    response=List[AgingPartnerSchema],
    summary="供应商应付账龄",
)
def get_payable_aging(request, filters: AgingFilters = Query(...)):
    """贸易一体：入库未付 + 期初未核；预付单独列。"""
    from core.erp.arap_service import aging_partner_rows

    return aging_partner_rows(
        direction='payable',
        as_of=filters.as_of_date,
        partner_id=filters.partner_id,
        only_with_balance=filters.only_with_balance,
        user=request.auth,
    )


@router.get(
    "/report/aging/payable/summary",
    response=AgingSummarySchema,
    summary="供应商应付账龄合计",
)
def get_payable_aging_summary(request, filters: AgingFilters = Query(...)):
    return _summarize_aging(get_payable_aging(request, filters))


_BUCKET_LABELS = {
    'opening': '期初欠款',
    'within_30': '0-30天',
    'within_60': '31-60天',
    'within_90': '61-90天',
    'over_90': '90天以上',
}


def _match_bucket(filters_bucket: Optional[str], bucket: str) -> bool:
    if not filters_bucket:
        return True
    return filters_bucket == bucket


@router.get(
    "/report/aging/receivable/details",
    response=List[AgingDocumentSchema],
    summary="客户应收账龄单据明细",
)
def get_receivable_aging_details(request, filters: AgingDetailFilters = Query(...)):
    from core.erp.base_model import Client
    from core.erp.sales_model import SalesOut

    as_of = filters.as_of_date or date.today()
    client = Client.objects.filter(id=filters.partner_id).first()
    if not client:
        return []

    from core.erp.arap_service import opening_open_amount, opening_settled_amount, sales_out_open_amount

    rows: list[dict] = []
    opening = Decimal(str(client.initial_arrears_amount or 0))
    opening_open = opening_open_amount(
        direction='receivable', partner_id=str(client.id), initial=opening,
    )
    if opening_open > 0 and _match_bucket(filters.bucket, 'opening'):
        settled_opening = opening_settled_amount(direction='receivable', partner_id=str(client.id))
        rows.append({
            'doc_type': 'opening',
            'doc_id': None,
            'doc_number': '期初欠款',
            'doc_date': None,
            'partner_id': str(client.id),
            'partner_name': client.name,
            'total_amount': opening,
            'settled_amount': settled_opening,
            'balance_amount': opening_open,
            'age_days': 0,
            'bucket': 'opening',
            'bucket_label': _BUCKET_LABELS['opening'],
            'status': None,
        })

    docs = SalesOut.objects.filter(
        client_id=filters.partner_id,
        status__in=_OPEN_DOC_STATUSES,
    ).select_related('client')

    for doc in docs:
        total = Decimal(str(doc.total_amount or 0))
        settled = Decimal(str(doc.received_amount or 0))
        remaining = sales_out_open_amount(doc)
        if remaining <= 0:
            continue
        doc_date = doc.out_date or as_of
        age_days = max((as_of - doc_date).days, 0)
        bucket = _bucket_key(age_days)
        if not _match_bucket(filters.bucket, bucket):
            continue
        rows.append({
            'doc_type': 'sales_out',
            'doc_id': str(doc.id),
            'doc_number': doc.number,
            'doc_date': doc.out_date,
            'partner_id': str(client.id),
            'partner_name': client.name,
            'total_amount': total,
            'settled_amount': settled,
            'balance_amount': remaining,
            'age_days': age_days,
            'bucket': bucket,
            'bucket_label': _BUCKET_LABELS[bucket],
            'status': doc.status,
        })

    rows.sort(key=lambda r: (-r['age_days'], -Decimal(str(r['balance_amount']))))
    return rows


@router.get(
    "/report/aging/payable/details",
    response=List[AgingDocumentSchema],
    summary="供应商应付账龄单据明细",
)
def get_payable_aging_details(request, filters: AgingDetailFilters = Query(...)):
    from core.erp.base_model import Supplier
    from core.erp.purchase_model import PurchaseIn

    as_of = filters.as_of_date or date.today()
    supplier = Supplier.objects.filter(id=filters.partner_id).first()
    if not supplier:
        return []

    from core.erp.arap_service import opening_open_amount, opening_settled_amount, purchase_in_open_amount

    rows: list[dict] = []
    opening = Decimal(str(supplier.initial_arrears_amount or 0))
    opening_open = opening_open_amount(
        direction='payable', partner_id=str(supplier.id), initial=opening,
    )
    if opening_open > 0 and _match_bucket(filters.bucket, 'opening'):
        settled_opening = opening_settled_amount(direction='payable', partner_id=str(supplier.id))
        rows.append({
            'doc_type': 'opening',
            'doc_id': None,
            'doc_number': '期初欠款',
            'doc_date': None,
            'partner_id': str(supplier.id),
            'partner_name': supplier.name,
            'total_amount': opening,
            'settled_amount': settled_opening,
            'balance_amount': opening_open,
            'age_days': 0,
            'bucket': 'opening',
            'bucket_label': _BUCKET_LABELS['opening'],
            'status': None,
        })

    docs = PurchaseIn.objects.filter(
        supplier_id=filters.partner_id,
        status__in=_OPEN_DOC_STATUSES,
    ).select_related('supplier')

    for doc in docs:
        total = Decimal(str(doc.total_amount or 0))
        settled = Decimal(str(doc.paid_amount or 0))
        remaining = purchase_in_open_amount(doc)
        if remaining <= 0:
            continue
        doc_date = doc.in_date or as_of
        age_days = max((as_of - doc_date).days, 0)
        bucket = _bucket_key(age_days)
        if not _match_bucket(filters.bucket, bucket):
            continue
        rows.append({
            'doc_type': 'purchase_in',
            'doc_id': str(doc.id),
            'doc_number': doc.number,
            'doc_date': doc.in_date,
            'partner_id': str(supplier.id),
            'partner_name': supplier.name,
            'total_amount': total,
            'settled_amount': settled,
            'balance_amount': remaining,
            'age_days': age_days,
            'bucket': bucket,
            'bucket_label': _BUCKET_LABELS[bucket],
            'status': doc.status,
        })

    rows.sort(key=lambda r: (-r['age_days'], -Decimal(str(r['balance_amount']))))
    return rows
