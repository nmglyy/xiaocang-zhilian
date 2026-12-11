# -*- coding: utf-8 -*-
"""S13：工作中心负荷视图 + 有限产能正排/倒排/插单（启发式，非 APS）"""
from __future__ import annotations

import json
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from typing import Optional

from django.db import transaction
from django.utils import timezone

from common.business_exceptions import raise_business_error
from common.error_codes import ErrorCode
from core.erp.manufacture_model import WorkOrder
from core.erp.money_utils import to_money
from core.erp.routing_model import WorkCalendar, WorkCalendarDay, WorkCenter, WorkOrderOp
from core.erp.schedule_model import ScheduleRun


def _qty(value) -> Decimal:
    return to_money(value or 0, '0.0001')


def _hours(value) -> Decimal:
    return to_money(value or 0, '0.01')


def _as_dt(d: date, end: bool = False) -> datetime:
    t = time(17, 0, 0) if end else time(8, 0, 0)
    dt = datetime.combine(d, t)
    if timezone.is_naive(dt):
        dt = timezone.make_aware(dt, timezone.get_current_timezone())
    return dt


def _day_list(start: date, end: date) -> list[date]:
    days = []
    cur = start
    while cur <= end:
        days.append(cur)
        cur += timedelta(days=1)
    return days


def _default_calendar() -> WorkCalendar | None:
    return (
        WorkCalendar.objects.filter(is_active=True, is_default=True).first()
        or WorkCalendar.objects.filter(is_active=True).first()
    )


def available_hours_for_day(work_center: WorkCenter, day: date, calendar: WorkCalendar | None = None) -> Decimal:
    """
    日可用工时 = 班次数 × 单班时长(daily_capacity) × 效率%。
    日历标记休息/假日/停机 → 0。
    """
    cal = calendar or _default_calendar()
    if cal:
        day_row = WorkCalendarDay.objects.filter(calendar=cal, day_date=day).first()
        if day_row and day_row.day_type in ('off', 'holiday', 'downtime'):
            return Decimal('0')
        # 无明细：周末默认休息
        if not day_row and day.weekday() >= 5:
            return Decimal('0')
        shift = day_row.shift_count if day_row else work_center.shift_count
    else:
        if day.weekday() >= 5:
            return Decimal('0')
        shift = work_center.shift_count or 1

    per_shift = _hours(work_center.daily_capacity)
    eff = _hours(work_center.efficiency) / Decimal('100')
    if eff <= 0:
        eff = Decimal('1')
    return _hours(Decimal(shift) * per_shift * eff)


def op_required_hours(op: WorkOrderOp, work_order: WorkOrder | None = None) -> Decimal:
    """工序需求工时：标准工时 × 计划数量（标准工时按单件）。"""
    wo = work_order or op.work_order
    qty = _qty(wo.plan_qty)
    std = _hours(op.std_hours)
    if std <= 0:
        return Decimal('0.01')  # 避免零工时无法排
    return _hours(std * qty)


def load_view(
    *,
    start_date: date | None = None,
    end_date: date | None = None,
    work_center_id: str | None = None,
) -> dict:
    """按中心/日汇总负荷率 = 已排工时 / 可用工时。"""
    today = date.today()
    start = start_date or today
    end = end_date or (today + timedelta(days=6))
    if end < start:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '结束日期不能早于开始日期')

    centers = WorkCenter.objects.filter(is_active=True, is_deleted=False)
    if work_center_id:
        centers = centers.filter(id=work_center_id)
    centers = list(centers.order_by('number'))
    calendar = _default_calendar()
    days = _day_list(start, end)

    # 预取计划工序
    ops = (
        WorkOrderOp.objects.filter(
            is_deleted=False,
            plan_start__isnull=False,
            plan_end__isnull=False,
            work_center_id__isnull=False,
            status__in=('pending', 'started'),
        )
        .filter(plan_start__date__lte=end, plan_end__date__gte=start)
        .select_related('work_order', 'work_center')
    )
    if work_center_id:
        ops = ops.filter(work_center_id=work_center_id)

    # center_id -> day -> planned hours
    planned: dict[str, dict[date, Decimal]] = {}
    for op in ops:
        cid = str(op.work_center_id)
        hours = op_required_hours(op)
        # 跨日均分
        p_start = op.plan_start.date() if hasattr(op.plan_start, 'date') else op.plan_start
        p_end = op.plan_end.date() if hasattr(op.plan_end, 'date') else op.plan_end
        span_days = [d for d in _day_list(p_start, p_end) if start <= d <= end]
        if not span_days:
            continue
        per = _hours(hours / Decimal(len(_day_list(p_start, p_end))))
        bucket = planned.setdefault(cid, {})
        for d in span_days:
            bucket[d] = _hours(bucket.get(d, Decimal('0')) + per)

    rows = []
    for wc in centers:
        cid = str(wc.id)
        day_rows = []
        for d in days:
            avail = available_hours_for_day(wc, d, calendar)
            used = planned.get(cid, {}).get(d, Decimal('0'))
            rate = to_money(used / avail, '0.0001') if avail > 0 else (Decimal('1') if used > 0 else Decimal('0'))
            day_rows.append(
                {
                    'date': d.isoformat(),
                    'available_hours': avail,
                    'planned_hours': used,
                    'load_rate': rate,
                    'overloaded': rate > Decimal('1'),
                }
            )
        rows.append(
            {
                'work_center_id': cid,
                'work_center_number': wc.number,
                'work_center_name': wc.name,
                'daily_capacity': wc.daily_capacity,
                'shift_count': wc.shift_count,
                'efficiency': wc.efficiency,
                'days': day_rows,
            }
        )
    return {
        'start_date': start.isoformat(),
        'end_date': end.isoformat(),
        'centers': rows,
    }


class _CapacityLedger:
    """内存日产能账本，排程时扣减。"""

    def __init__(self, centers: list[WorkCenter], horizon_start: date, horizon_end: date):
        self.calendar = _default_calendar()
        self.remain: dict[str, dict[date, Decimal]] = {}
        self.centers = {str(c.id): c for c in centers}
        for c in centers:
            cid = str(c.id)
            self.remain[cid] = {}
            for d in _day_list(horizon_start, horizon_end):
                self.remain[cid][d] = available_hours_for_day(c, d, self.calendar)

    def place_forward(self, center_id: str, hours: Decimal, from_day: date) -> tuple[date, date] | None:
        """从 from_day 起正向占用，返回 (start_day, end_day)。"""
        cid = str(center_id)
        if cid not in self.remain:
            return None
        need = _hours(hours)
        if need <= 0:
            return from_day, from_day
        days = sorted(d for d in self.remain[cid] if d >= from_day)
        start_day = None
        end_day = None
        for d in days:
            avail = self.remain[cid][d]
            if avail <= 0:
                continue
            take = min(avail, need)
            self.remain[cid][d] = _hours(avail - take)
            need = _hours(need - take)
            if start_day is None:
                start_day = d
            end_day = d
            if need <= 0:
                return start_day, end_day
        return None  # 产能不足

    def place_backward(self, center_id: str, hours: Decimal, to_day: date) -> tuple[date, date] | None:
        """向 to_day 倒排占用，返回 (start_day, end_day)。"""
        cid = str(center_id)
        if cid not in self.remain:
            return None
        need = _hours(hours)
        if need <= 0:
            return to_day, to_day
        days = sorted((d for d in self.remain[cid] if d <= to_day), reverse=True)
        start_day = None
        end_day = None
        for d in days:
            avail = self.remain[cid][d]
            if avail <= 0:
                continue
            take = min(avail, need)
            self.remain[cid][d] = _hours(avail - take)
            need = _hours(need - take)
            if end_day is None:
                end_day = d
            start_day = d
            if need <= 0:
                return start_day, end_day
        return None


def _schedulable_work_orders(work_order_ids: list[str] | None = None):
    qs = (
        WorkOrder.objects.filter(
            is_deleted=False,
            status__in=('draft', 'released', 'processing'),
        )
        .prefetch_related('ops')
        .order_by('schedule_priority', 'plan_date', 'number')
    )
    if work_order_ids:
        qs = qs.filter(id__in=work_order_ids)
    return list(qs)


@transaction.atomic
def run_schedule(
    *,
    mode: str = 'forward',
    start_date: date | None = None,
    due_date: date | None = None,
    work_order_ids: list[str] | None = None,
    insert_work_order_id: str | None = None,
    insert_priority: int = 1,
    horizon_days: int = 60,
) -> ScheduleRun:
    """
    启发式排程：
    - forward：从 start_date 正排，冲突顺延
    - backward：按 due_date 倒排；不可行时写 earliest_feasible_date
    - insert：提升插单工单优先级后整体重排，返回影响面
    """
    if mode not in ('forward', 'backward', 'insert'):
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '排程模式无效')

    today = date.today()
    if mode == 'insert':
        if not insert_work_order_id:
            raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '插单须指定工单')
        wo = WorkOrder.objects.filter(id=insert_work_order_id, is_deleted=False).first()
        if not wo:
            raise_business_error(ErrorCode.COMMON_NOT_FOUND, '插单工单不存在')
        wo.schedule_priority = insert_priority
        wo.save(update_fields=['schedule_priority', 'sys_update_datetime'])
        mode_eff = 'forward'
        anchor = start_date or today
    elif mode == 'backward':
        mode_eff = 'backward'
        anchor = due_date or today + timedelta(days=14)
    else:
        mode_eff = 'forward'
        anchor = start_date or today

    if mode_eff == 'forward':
        horizon_start = anchor
        horizon_end = anchor + timedelta(days=horizon_days)
    else:
        horizon_end = anchor
        horizon_start = anchor - timedelta(days=horizon_days)

    centers = list(WorkCenter.objects.filter(is_active=True, is_deleted=False))
    ledger = _CapacityLedger(centers, horizon_start, horizon_end)

    work_orders = _schedulable_work_orders(work_order_ids)
    # 插单时先收集原计划以便影响面对比
    affected_before: dict[str, tuple] = {}
    if mode == 'insert':
        for wo in work_orders:
            for op in wo.ops.all():
                if op.plan_start or op.plan_end:
                    affected_before[str(op.id)] = (op.plan_start, op.plan_end)

    # 清除待排工序计划（仅可排状态）
    all_ops: list[WorkOrderOp] = []
    for wo in work_orders:
        for op in wo.ops.filter(status__in=('pending', 'started')).order_by('seq'):
            all_ops.append(op)
    if all_ops:
        for op in all_ops:
            op.plan_start = None
            op.plan_end = None
        WorkOrderOp.objects.bulk_update(all_ops, ['plan_start', 'plan_end'])

    placed = 0
    delayed = 0
    details = []
    earliest_feasible: date | None = None
    failed_ops = []

    for wo in work_orders:
        ops = list(wo.ops.filter(status__in=('pending', 'started')).order_by('seq'))
        if not ops:
            continue
        if mode_eff == 'forward':
            cursor = max(anchor, wo.plan_date or anchor)
            for op in ops:
                if not op.work_center_id or op.is_outsource:
                    # 外协/无中心：按标准工时顺延日历日，不占产能
                    hours = op_required_hours(op, wo)
                    days_need = max(1, int((hours / Decimal('8')).to_integral_value(rounding='ROUND_CEILING')))
                    start_d = cursor
                    end_d = cursor + timedelta(days=days_need - 1)
                    op.plan_start = _as_dt(start_d)
                    op.plan_end = _as_dt(end_d, end=True)
                    op.save(update_fields=['plan_start', 'plan_end', 'sys_update_datetime'])
                    cursor = end_d + timedelta(days=1)
                    placed += 1
                    continue
                hours = op_required_hours(op, wo)
                slot = ledger.place_forward(str(op.work_center_id), hours, cursor)
                if not slot:
                    delayed += 1
                    failed_ops.append(str(op.id))
                    details.append(
                        {
                            'work_order': wo.number,
                            'op': op.name,
                            'error': '产能不足，无法在地平线内排下',
                        }
                    )
                    break
                start_d, end_d = slot
                if start_d > cursor:
                    delayed += 1
                op.plan_start = _as_dt(start_d)
                op.plan_end = _as_dt(end_d, end=True)
                op.save(update_fields=['plan_start', 'plan_end', 'sys_update_datetime'])
                placed += 1
                cursor = end_d  # 同日可衔接下道；下道至少从当日起
                details.append(
                    {
                        'work_order': wo.number,
                        'op': op.name,
                        'plan_start': start_d.isoformat(),
                        'plan_end': end_d.isoformat(),
                        'hours': float(hours),
                    }
                )
        else:
            # 倒排：从交期往前，工序逆序
            cursor = wo.plan_date or anchor
            # 用工单 plan_date 作为交期优先，否则用 anchor
            due = wo.plan_date or anchor
            cursor = due
            for op in reversed(ops):
                if not op.work_center_id or op.is_outsource:
                    hours = op_required_hours(op, wo)
                    days_need = max(1, int((hours / Decimal('8')).to_integral_value(rounding='ROUND_CEILING')))
                    end_d = cursor
                    start_d = cursor - timedelta(days=days_need - 1)
                    op.plan_start = _as_dt(start_d)
                    op.plan_end = _as_dt(end_d, end=True)
                    op.save(update_fields=['plan_start', 'plan_end', 'sys_update_datetime'])
                    cursor = start_d - timedelta(days=1)
                    placed += 1
                    continue
                hours = op_required_hours(op, wo)
                slot = ledger.place_backward(str(op.work_center_id), hours, cursor)
                if not slot:
                    delayed += 1
                    failed_ops.append(str(op.id))
                    # 正排求最早可行交期
                    fwd = _CapacityLedger(centers, today, today + timedelta(days=horizon_days))
                    # 简化：从 today 正排该工单估算完工日
                    est_cursor = today
                    ok = True
                    for fop in ops:
                        if not fop.work_center_id or fop.is_outsource:
                            h = op_required_hours(fop, wo)
                            dn = max(1, int((h / Decimal('8')).to_integral_value(rounding='ROUND_CEILING')))
                            est_cursor = est_cursor + timedelta(days=dn)
                            continue
                        h = op_required_hours(fop, wo)
                        s = fwd.place_forward(str(fop.work_center_id), h, est_cursor)
                        if not s:
                            ok = False
                            break
                        est_cursor = s[1]
                    if ok:
                        earliest_feasible = est_cursor
                    details.append(
                        {
                            'work_order': wo.number,
                            'op': op.name,
                            'error': '倒排不可行',
                            'earliest_feasible_date': earliest_feasible.isoformat()
                            if earliest_feasible
                            else None,
                        }
                    )
                    break
                start_d, end_d = slot
                op.plan_start = _as_dt(start_d)
                op.plan_end = _as_dt(end_d, end=True)
                op.save(update_fields=['plan_start', 'plan_end', 'sys_update_datetime'])
                placed += 1
                cursor = start_d
                details.append(
                    {
                        'work_order': wo.number,
                        'op': op.name,
                        'plan_start': start_d.isoformat(),
                        'plan_end': end_d.isoformat(),
                        'hours': float(hours),
                    }
                )

    impact = []
    if mode == 'insert':
        for wo in work_orders:
            for op in wo.ops.all():
                before = affected_before.get(str(op.id))
                after = (op.plan_start, op.plan_end)
                if before and before != after:
                    impact.append(
                        {
                            'work_order': wo.number,
                            'op': op.name,
                            'before_start': before[0].isoformat() if before[0] else None,
                            'before_end': before[1].isoformat() if before[1] else None,
                            'after_start': after[0].isoformat() if after[0] else None,
                            'after_end': after[1].isoformat() if after[1] else None,
                        }
                    )
        details.append({'impact': impact, 'impact_count': len(impact)})

    status = 'completed'
    if failed_ops and placed:
        status = 'partial'
    elif failed_ops and not placed:
        status = 'failed'

    msg = f'{mode} 完成：工单{len(work_orders)} 工序{placed} 延期/冲突{delayed}'
    if earliest_feasible:
        msg += f'；最早可行交期 {earliest_feasible.isoformat()}'
    if mode == 'insert':
        msg += f'；影响工序 {len(impact)}'

    run = ScheduleRun(
        number=ScheduleRun.get_number(),
        mode=mode,
        status=status,
        start_date=anchor,
        work_order_count=len(work_orders),
        op_count=placed,
        delayed_count=delayed,
        earliest_feasible_date=earliest_feasible,
        message=msg,
        detail_json=json.dumps(details, ensure_ascii=False, default=str),
    )
    run.save()
    return run


def list_schedule_runs(limit: int = 50) -> list[ScheduleRun]:
    return list(ScheduleRun.objects.filter(is_deleted=False)[:limit])


def work_order_schedule_detail(work_order: WorkOrder) -> dict:
    """工单排程详情：计划 vs 实际偏差。"""
    ops = []
    for op in work_order.ops.select_related('work_center').order_by('seq'):
        plan_hours = None
        actual_hours = _hours(op.actual_hours)
        delay_hours = None
        if op.plan_end and op.finished_at:
            delay_hours = _hours(
                Decimal(str((op.finished_at - op.plan_end).total_seconds() / 3600))
            )
        ops.append(
            {
                'id': str(op.id),
                'seq': op.seq,
                'name': op.name,
                'work_center_id': str(op.work_center_id) if op.work_center_id else None,
                'work_center_name': op.work_center.name if op.work_center_id else None,
                'std_hours': op.std_hours,
                'required_hours': op_required_hours(op, work_order),
                'plan_start': op.plan_start,
                'plan_end': op.plan_end,
                'started_at': op.started_at,
                'finished_at': op.finished_at,
                'actual_hours': actual_hours,
                'delay_hours': delay_hours,
                'status': op.status,
            }
        )
    return {
        'work_order_id': str(work_order.id),
        'number': work_order.number,
        'schedule_priority': work_order.schedule_priority,
        'plan_date': work_order.plan_date,
        'ops': ops,
    }
