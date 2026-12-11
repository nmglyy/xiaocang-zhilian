# -*- coding: utf-8 -*-
"""S53：列表导出（工单 / 账龄）的表头与单元格格式化。

放在服务层而不是接口里，是因为「导出和页面同口径」这件事必须可测：
接口层只负责取数 + 套 `csv_response`，格式化规则在这里。
"""
from __future__ import annotations

from decimal import Decimal


def _qty(value) -> str:
    """数量去掉无意义的尾零：5.0000 → 5，1.2500 → 1.25。"""
    if value in (None, ''):
        return ''
    return format(Decimal(str(value)).normalize(), 'f')


def _money(value) -> str:
    if value in (None, ''):
        return ''
    return f'{Decimal(str(value)):.2f}'


def _date(value) -> str:
    return value.isoformat() if value else ''


WORK_ORDER_HEADER = [
    '工单号',
    '产成品编号',
    '产成品名称',
    '状态',
    '计划数量',
    '已完工',
    '仓库',
    '计划日期',
    '开工日期',
    '完工日期',
    '来源',
    '来源单号',
]


def work_order_export(qs) -> tuple[list, list]:
    """工单导出。qs 需已 select_related('product', 'warehouse')。"""
    rows = []
    for wo in qs:
        rows.append(
            [
                wo.number,
                getattr(wo.product, 'number', '') or '',
                getattr(wo.product, 'name', '') or '',
                wo.get_status_display(),
                _qty(wo.plan_qty),
                _qty(wo.completed_qty),
                getattr(wo.warehouse, 'name', '') or '',
                _date(wo.plan_date),
                _date(wo.start_date),
                _date(wo.finish_date),
                wo.get_source_type_display(),
                wo.source_number or '',
            ]
        )
    return WORK_ORDER_HEADER, rows


AGING_HEADER = [
    '往来单位编码',
    '往来单位名称',
    '期初未核',
    '0-30天',
    '31-60天',
    '61-90天',
    '90天以上',
    '预收/预付',
    '合计',
    '净额',
]


def aging_export(rows: list[dict]) -> tuple[list, list]:
    """账龄导出（应收/应付共用）。不做合计行——Excel 自己能 SUM，
    混一行汇总反而会让「选择整列求和」的结果翻倍。"""
    out = []
    for r in rows:
        out.append(
            [
                r.get('partner_number') or '',
                r.get('partner_name') or '',
                _money(r.get('opening_amount')),
                _money(r.get('within_30')),
                _money(r.get('within_60')),
                _money(r.get('within_90')),
                _money(r.get('over_90')),
                _money(r.get('advance_amount')),
                _money(r.get('total_amount')),
                _money(r.get('net_amount')),
            ]
        )
    return AGING_HEADER, out
