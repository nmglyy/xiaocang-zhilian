# -*- coding: utf-8 -*-
"""S13：负荷 / 排程 API"""
import json
from datetime import date
from typing import List, Optional

from django.shortcuts import get_object_or_404
from ninja import Router, Schema

from core.erp.manufacture_model import WorkOrder
from core.erp.schedule_model import ScheduleRun
from core.erp.schedule_service import (
    list_schedule_runs,
    load_view,
    run_schedule,
    work_order_schedule_detail,
)

router = Router()


class ScheduleRunIn(Schema):
    mode: str = 'forward'
    start_date: Optional[date] = None
    due_date: Optional[date] = None
    work_order_ids: Optional[List[str]] = None
    insert_work_order_id: Optional[str] = None
    insert_priority: int = 1
    horizon_days: int = 60


class PriorityIn(Schema):
    schedule_priority: int = 100


def _run_out(run: ScheduleRun) -> dict:
    detail = None
    if run.detail_json:
        try:
            detail = json.loads(run.detail_json)
        except Exception:
            detail = run.detail_json
    return {
        'id': str(run.id),
        'number': run.number,
        'mode': run.mode,
        'mode_display': run.get_mode_display(),
        'status': run.status,
        'status_display': run.get_status_display(),
        'start_date': run.start_date,
        'work_order_count': run.work_order_count,
        'op_count': run.op_count,
        'delayed_count': run.delayed_count,
        'earliest_feasible_date': run.earliest_feasible_date,
        'message': run.message,
        'detail': detail,
    }


@router.get('/schedule/load', summary='工作中心负荷视图')
def api_load_view(
    request,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    work_center_id: Optional[str] = None,
):
    return load_view(
        start_date=start_date, end_date=end_date, work_center_id=work_center_id
    )


@router.get('/schedule/runs', summary='排程运行列表')
def api_list_runs(request):
    return [_run_out(r) for r in list_schedule_runs()]


@router.get('/schedule/runs/{run_id}', summary='排程运行详情')
def api_get_run(request, run_id: str):
    run = get_object_or_404(ScheduleRun, id=run_id, is_deleted=False)
    return _run_out(run)


@router.post('/schedule/run', summary='执行排程（正排/倒排/插单）')
def api_run_schedule(request, data: ScheduleRunIn):
    run = run_schedule(
        mode=data.mode,
        start_date=data.start_date,
        due_date=data.due_date,
        work_order_ids=data.work_order_ids,
        insert_work_order_id=data.insert_work_order_id,
        insert_priority=data.insert_priority,
        horizon_days=data.horizon_days,
    )
    return _run_out(run)


@router.get('/schedule/work-order/{wo_id}', summary='工单排程详情')
def api_wo_schedule(request, wo_id: str):
    wo = get_object_or_404(WorkOrder, id=wo_id, is_deleted=False)
    return work_order_schedule_detail(wo)


@router.put('/schedule/work-order/{wo_id}/priority', summary='设置工单排程优先级')
def api_set_priority(request, wo_id: str, data: PriorityIn):
    wo = get_object_or_404(WorkOrder, id=wo_id, is_deleted=False)
    wo.schedule_priority = data.schedule_priority
    wo.save(update_fields=['schedule_priority', 'sys_update_datetime'])
    return work_order_schedule_detail(wo)
