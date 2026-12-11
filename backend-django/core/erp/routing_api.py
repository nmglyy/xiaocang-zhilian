# -*- coding: utf-8 -*-
"""工艺 / 工作中心 / 工厂日历 API"""
from typing import List

from django.db import transaction
from django.shortcuts import get_object_or_404
from ninja import Query, Router
from ninja.pagination import paginate

from common.business_exceptions import raise_business_error
from common.error_codes import ErrorCode
from common.fu_crud import delete, retrieve
from common.fu_pagination import MyPagination
from common.fu_schema import response_success
from core.erp.routing_model import (
    Routing,
    RoutingOp,
    WorkCalendar,
    WorkCalendarDay,
    WorkCenter,
    Workshop,
)
from core.erp.routing_schema import (
    RoutingDetailSchema,
    RoutingFilters,
    RoutingSchemaIn,
    RoutingSchemaOut,
    WorkCalendarDetailSchema,
    WorkCalendarFilters,
    WorkCalendarSchemaIn,
    WorkCalendarSchemaOut,
    WorkCenterFilters,
    WorkCenterSchemaIn,
    WorkCenterSchemaOut,
    WorkingDayCheckSchema,
    WorkingDayResultSchema,
    WorkshopFilters,
    WorkshopSchemaIn,
    WorkshopSchemaOut,
)
from core.erp.routing_service import get_default_calendar, is_working_day

router = Router()


# ==================== 车间 ====================

@router.get('/workshop', response=List[WorkshopSchemaOut], summary='车间列表')
@paginate(MyPagination)
def list_workshops(request, filters: WorkshopFilters = Query(...)):
    return retrieve(request, Workshop, filters)


@router.get('/workshop/all', response=List[WorkshopSchemaOut], summary='全部车间')
def list_all_workshops(request):
    return Workshop.objects.filter(is_active=True).order_by('number')


@router.post('/workshop', response=WorkshopSchemaOut, summary='创建车间')
def create_workshop(request, data: WorkshopSchemaIn):
    obj = Workshop(
        number=data.number or Workshop.get_number(),
        name=data.name,
        factory_id=data.factory_id,
        is_active=data.is_active,
        remark=data.remark,
    )
    obj.sys_creator = request.auth
    obj.save()
    return obj


@router.put('/workshop/{ws_id}', response=WorkshopSchemaOut, summary='更新车间')
def update_workshop(request, ws_id: str, data: WorkshopSchemaIn):
    obj = get_object_or_404(Workshop, id=ws_id)
    if data.number:
        obj.number = data.number
    obj.name = data.name
    obj.factory_id = data.factory_id
    obj.is_active = data.is_active
    obj.remark = data.remark
    obj.save()
    return obj


@router.delete('/workshop/{ws_id}', summary='删除车间')
def delete_workshop(request, ws_id: str):
    if WorkCenter.objects.filter(workshop_id=ws_id).exists():
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '车间下仍有工作中心，不可删除')
    return delete(ws_id, Workshop)


# ==================== 工作中心 ====================

@router.get('/work-center', response=List[WorkCenterSchemaOut], summary='工作中心列表')
@paginate(MyPagination)
def list_work_centers(request, filters: WorkCenterFilters = Query(...)):
    return retrieve(request, WorkCenter, filters)


@router.get('/work-center/all', response=List[WorkCenterSchemaOut], summary='全部工作中心')
def list_all_work_centers(request):
    return WorkCenter.objects.filter(is_active=True).select_related('workshop').order_by('number')


@router.get('/work-center/{wc_id}', response=WorkCenterSchemaOut, summary='工作中心详情')
def get_work_center(request, wc_id: str):
    return get_object_or_404(WorkCenter.objects.select_related('workshop'), id=wc_id)


@router.post('/work-center', response=WorkCenterSchemaOut, summary='创建工作中心')
def create_work_center(request, data: WorkCenterSchemaIn):
    obj = WorkCenter(
        number=data.number or WorkCenter.get_number(),
        name=data.name,
        workshop_id=data.workshop_id,
        daily_capacity=data.daily_capacity,
        shift_count=data.shift_count,
        efficiency=data.efficiency,
        is_outsource=data.is_outsource,
        is_active=data.is_active,
        remark=data.remark,
    )
    obj.sys_creator = request.auth
    obj.save()
    return WorkCenter.objects.select_related('workshop').get(id=obj.id)


@router.put('/work-center/{wc_id}', response=WorkCenterSchemaOut, summary='更新工作中心')
def update_work_center(request, wc_id: str, data: WorkCenterSchemaIn):
    obj = get_object_or_404(WorkCenter, id=wc_id)
    if data.number:
        obj.number = data.number
    obj.name = data.name
    obj.workshop_id = data.workshop_id
    obj.daily_capacity = data.daily_capacity
    obj.shift_count = data.shift_count
    obj.efficiency = data.efficiency
    obj.is_outsource = data.is_outsource
    obj.is_active = data.is_active
    obj.remark = data.remark
    obj.save()
    return WorkCenter.objects.select_related('workshop').get(id=obj.id)


@router.delete('/work-center/{wc_id}', summary='删除工作中心')
def delete_work_center(request, wc_id: str):
    if RoutingOp.objects.filter(work_center_id=wc_id).exists():
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '工作中心已被工艺工序引用，不可删除')
    return delete(wc_id, WorkCenter)


# ==================== 工艺路线 ====================

def _routing_detail(rid: str):
    return (
        Routing.objects.select_related('product')
        .prefetch_related('ops__work_center')
        .get(id=rid)
    )


def _save_routing_ops(routing: Routing, ops):
    seen = set()
    for op in ops:
        if op.seq in seen:
            raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, f'工序序重复: {op.seq}')
        seen.add(op.seq)
        if not op.name:
            raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '工序名称不能为空')
        RoutingOp.objects.create(
            routing=routing,
            seq=op.seq,
            name=op.name,
            work_center_id=op.work_center_id,
            std_hours=op.std_hours or 0,
            is_outsource=op.is_outsource,
            remark=op.remark,
        )


@router.get('/routing', response=List[RoutingSchemaOut], summary='工艺路线列表')
@paginate(MyPagination)
def list_routings(request, filters: RoutingFilters = Query(...)):
    return retrieve(request, Routing, filters)


@router.get('/routing/number/next', summary='下一路线编号')
def next_routing_number(request):
    return {'number': Routing.get_number()}


@router.get('/routing/product/{product_id}/active', response=List[RoutingSchemaOut], summary='产成品可用工艺')
def list_active_routings_for_product(request, product_id: str):
    return (
        Routing.objects.filter(product_id=product_id, is_active=True)
        .select_related('product')
        .order_by('-sys_create_datetime')
    )


@router.get('/routing/{rid}', response=RoutingDetailSchema, summary='工艺路线详情')
def get_routing(request, rid: str):
    return get_object_or_404(
        Routing.objects.select_related('product').prefetch_related('ops__work_center'),
        id=rid,
    )


@router.post('/routing', response=RoutingDetailSchema, summary='创建工艺路线')
def create_routing(request, data: RoutingSchemaIn):
    with transaction.atomic():
        if not data.ops:
            raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '工艺路线至少需要一道工序')
        routing = Routing(
            number=data.number or Routing.get_number(),
            product_id=data.product_id,
            version=data.version or '1.0',
            is_active=data.is_active,
            remark=data.remark,
        )
        routing.sys_creator = request.auth
        routing.save()
        _save_routing_ops(routing, data.ops)
    return _routing_detail(routing.id)


@router.put('/routing/{rid}', response=RoutingDetailSchema, summary='更新工艺路线')
def update_routing(request, rid: str, data: RoutingSchemaIn):
    from core.erp.manufacture_model import WorkOrder

    routing = get_object_or_404(Routing, id=rid)
    if WorkOrder.objects.filter(
        routing=routing, status__in=['released', 'processing', 'completed', 'closed']
    ).exists():
        raise_business_error(
            ErrorCode.COMMON_VALIDATION_ERROR,
            '工艺路线已被工单使用，禁止整单覆盖；可新建版本',
        )
    with transaction.atomic():
        if not data.ops:
            raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '工艺路线至少需要一道工序')
        routing.product_id = data.product_id
        routing.version = data.version or routing.version
        routing.is_active = data.is_active
        routing.remark = data.remark
        if data.number:
            routing.number = data.number
        routing.save()
        routing.ops.all().delete()
        _save_routing_ops(routing, data.ops)
    return _routing_detail(routing.id)


@router.delete('/routing/{rid}', summary='删除工艺路线')
def delete_routing(request, rid: str):
    from core.erp.manufacture_model import WorkOrder

    routing = get_object_or_404(Routing, id=rid)
    if WorkOrder.objects.filter(routing=routing).exclude(status='cancelled').exists():
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '工艺路线已关联工单，不可删除')
    return delete(rid, Routing)


# ==================== 工厂日历 ====================

def _calendar_detail(cid: str):
    return WorkCalendar.objects.prefetch_related('days').get(id=cid)


@router.get('/work-calendar', response=List[WorkCalendarSchemaOut], summary='工厂日历列表')
@paginate(MyPagination)
def list_work_calendars(request, filters: WorkCalendarFilters = Query(...)):
    return retrieve(request, WorkCalendar, filters)


@router.get('/work-calendar/number/next', summary='下一日历编号')
def next_calendar_number(request):
    return {'number': WorkCalendar.get_number()}


@router.get('/work-calendar/{cid}', response=WorkCalendarDetailSchema, summary='工厂日历详情')
def get_work_calendar(request, cid: str):
    return get_object_or_404(WorkCalendar.objects.prefetch_related('days'), id=cid)


@router.post('/work-calendar', response=WorkCalendarDetailSchema, summary='创建工厂日历')
def create_work_calendar(request, data: WorkCalendarSchemaIn):
    valid_types = {c[0] for c in WorkCalendarDay.DAY_TYPE_CHOICES}
    with transaction.atomic():
        if data.is_default:
            WorkCalendar.objects.filter(is_default=True).update(is_default=False)
        cal = WorkCalendar(
            number=data.number or WorkCalendar.get_number(),
            name=data.name,
            is_default=data.is_default,
            is_active=data.is_active,
            remark=data.remark,
        )
        cal.sys_creator = request.auth
        cal.save()
        for day in data.days:
            if day.day_type not in valid_types:
                raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, f'无效日类型: {day.day_type}')
            WorkCalendarDay.objects.create(
                calendar=cal,
                day_date=day.day_date,
                day_type=day.day_type,
                shift_count=day.shift_count or 1,
                remark=day.remark,
            )
    return _calendar_detail(cal.id)


@router.put('/work-calendar/{cid}', response=WorkCalendarDetailSchema, summary='更新工厂日历')
def update_work_calendar(request, cid: str, data: WorkCalendarSchemaIn):
    cal = get_object_or_404(WorkCalendar, id=cid)
    valid_types = {c[0] for c in WorkCalendarDay.DAY_TYPE_CHOICES}
    with transaction.atomic():
        if data.is_default:
            WorkCalendar.objects.exclude(id=cal.id).filter(is_default=True).update(is_default=False)
        if data.number:
            cal.number = data.number
        cal.name = data.name
        cal.is_default = data.is_default
        cal.is_active = data.is_active
        cal.remark = data.remark
        cal.save()
        cal.days.all().delete()
        for day in data.days:
            if day.day_type not in valid_types:
                raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, f'无效日类型: {day.day_type}')
            WorkCalendarDay.objects.create(
                calendar=cal,
                day_date=day.day_date,
                day_type=day.day_type,
                shift_count=day.shift_count or 1,
                remark=day.remark,
            )
    return _calendar_detail(cal.id)


@router.delete('/work-calendar/{cid}', summary='删除工厂日历')
def delete_work_calendar(request, cid: str):
    return delete(cid, WorkCalendar)


@router.post(
    '/work-calendar/check-working-day',
    response=WorkingDayResultSchema,
    summary='判定工作日',
)
def api_check_working_day(request, data: WorkingDayCheckSchema):
    cal = None
    if data.calendar_id:
        cal = get_object_or_404(WorkCalendar, id=data.calendar_id)
    else:
        cal = get_default_calendar()
    return {
        'day': data.day,
        'is_working_day': is_working_day(cal, data.day),
        'calendar_id': str(cal.id) if cal else None,
        'calendar_name': cal.name if cal else None,
    }
