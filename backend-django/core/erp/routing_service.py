# -*- coding: utf-8 -*-
"""工艺服务：工单工序快照、日历工作日判定"""
from __future__ import annotations

from datetime import date, timedelta
from typing import Optional

from django.db import transaction

from common.business_exceptions import raise_business_error
from common.error_codes import ErrorCode
from core.erp.manufacture_model import WorkOrder
from core.erp.routing_model import Routing, WorkCalendar, WorkCalendarDay, WorkOrderOp


def get_active_routing_for_product(product_id: str) -> Optional[Routing]:
    return (
        Routing.objects.filter(product_id=product_id, is_active=True)
        .prefetch_related('ops__work_center')
        .order_by('-sys_create_datetime')
        .first()
    )


@transaction.atomic
def snapshot_ops_from_routing(work_order: WorkOrder) -> list[WorkOrderOp]:
    """下达时按工艺路线生成工单工序快照。"""
    WorkOrderOp.objects.filter(work_order=work_order).delete()
    if not work_order.routing_id:
        return []
    routing = (
        Routing.objects.filter(id=work_order.routing_id)
        .prefetch_related('ops__work_center')
        .first()
    )
    if not routing:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '工艺路线不存在')
    if str(routing.product_id) != str(work_order.product_id):
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '工艺路线产成品与工单不一致')
    ops = list(routing.ops.all())
    if not ops:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '工艺路线无工序，无法下达')
    created = []
    for op in ops:
        created.append(
            WorkOrderOp.objects.create(
                work_order=work_order,
                seq=op.seq,
                name=op.name,
                work_center_id=op.work_center_id,
                std_hours=op.std_hours,
                is_outsource=op.is_outsource,
                status='pending',
                remark=op.remark,
            )
        )
    return created


def is_working_day(calendar: WorkCalendar | None, day: date) -> bool:
    """判定是否工作日：有日明细按明细；无明细则周一~周五视为工作日。"""
    if calendar is None:
        return day.weekday() < 5
    row = WorkCalendarDay.objects.filter(calendar=calendar, day_date=day).first()
    if row:
        return row.day_type == 'work'
    return day.weekday() < 5


def next_working_day(
    calendar: WorkCalendar | None,
    start: date,
    *,
    include_start: bool = False,
    max_scan: int = 366,
) -> date:
    """取下一个工作日（排程用）。"""
    cur = start if include_start else start + timedelta(days=1)
    for _ in range(max_scan):
        if is_working_day(calendar, cur):
            return cur
        cur += timedelta(days=1)
    raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '找不到可用工作日')


def get_default_calendar() -> Optional[WorkCalendar]:
    return (
        WorkCalendar.objects.filter(is_active=True, is_default=True).first()
        or WorkCalendar.objects.filter(is_active=True).order_by('number').first()
    )
