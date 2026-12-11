# -*- coding: utf-8 -*-
"""S14：设备台账 / OEE / MES 上报 API"""
from datetime import date, datetime
from decimal import Decimal
from typing import List, Optional

from django.shortcuts import get_object_or_404
from ninja import Router, Schema
from ninja.errors import HttpError

from common.fu_idempotency import idempotent
from core.erp.equipment_model import Equipment, EquipmentEvent
from core.erp.equipment_service import (
    calc_oee,
    create_equipment,
    delete_oee_record,
    list_oee,
    list_oee_records,
    mes_ingest,
    oee_record_to_dict,
    record_equipment_event,
    update_equipment_status,
    upsert_oee_record,
    verify_mes_token,
)

router = Router()


class EquipmentIn(Schema):
    number: Optional[str] = None
    name: str
    work_center_id: Optional[str] = None
    line_name: Optional[str] = None
    status: str = 'idle'
    rated_speed: Decimal = Decimal('0')
    is_active: bool = True
    remark: Optional[str] = None


class EquipmentUpdateIn(Schema):
    name: Optional[str] = None
    work_center_id: Optional[str] = None
    line_name: Optional[str] = None
    rated_speed: Optional[Decimal] = None
    is_active: Optional[bool] = None
    remark: Optional[str] = None


class StatusIn(Schema):
    status: str
    remark: Optional[str] = None


class EventIn(Schema):
    event_type: str = 'output'
    status: Optional[str] = None
    good_qty: Decimal = Decimal('0')
    scrap_qty: Decimal = Decimal('0')
    run_minutes: Decimal = Decimal('0')
    down_minutes: Decimal = Decimal('0')
    planned_minutes: Decimal = Decimal('0')
    event_time: Optional[datetime] = None
    idempotency_key: Optional[str] = None
    remark: Optional[str] = None


class MesIngestIn(Schema):
    equipment_number: str
    event_type: str = 'output'
    status: Optional[str] = None
    good_qty: Decimal = Decimal('0')
    scrap_qty: Decimal = Decimal('0')
    run_minutes: Decimal = Decimal('0')
    down_minutes: Decimal = Decimal('0')
    planned_minutes: Decimal = Decimal('0')
    event_time: Optional[datetime] = None
    idempotency_key: str
    remark: Optional[str] = None


def _eq_out(eq: Equipment) -> dict:
    return {
        'id': str(eq.id),
        'number': eq.number,
        'name': eq.name,
        'work_center_id': str(eq.work_center_id) if eq.work_center_id else None,
        'work_center_name': eq.work_center.name if eq.work_center_id else None,
        'line_name': eq.line_name,
        'status': eq.status,
        'status_display': eq.get_status_display(),
        'rated_speed': eq.rated_speed,
        'is_active': eq.is_active,
        'remark': eq.remark,
    }


def _evt_out(evt: EquipmentEvent) -> dict:
    return {
        'id': str(evt.id),
        'equipment_id': str(evt.equipment_id),
        'equipment_number': evt.equipment.number if evt.equipment_id else None,
        'event_type': evt.event_type,
        'event_type_display': evt.get_event_type_display(),
        'status': evt.status,
        'good_qty': evt.good_qty,
        'scrap_qty': evt.scrap_qty,
        'run_minutes': evt.run_minutes,
        'down_minutes': evt.down_minutes,
        'planned_minutes': evt.planned_minutes,
        'event_time': evt.event_time,
        'source': evt.source,
        'idempotency_key': evt.idempotency_key,
        'remark': evt.remark,
    }


@router.get('/equipment', summary='设备列表')
def list_equipment(request, work_center_id: Optional[str] = None, status: Optional[str] = None):
    qs = Equipment.objects.select_related('work_center').filter(is_deleted=False)
    if work_center_id:
        qs = qs.filter(work_center_id=work_center_id)
    if status:
        qs = qs.filter(status=status)
    return [_eq_out(e) for e in qs.order_by('number')[:300]]


@router.post('/equipment', summary='创建设备')
def api_create_equipment(request, data: EquipmentIn):
    eq = create_equipment(
        number=data.number,
        name=data.name,
        work_center_id=data.work_center_id,
        line_name=data.line_name,
        status=data.status,
        rated_speed=data.rated_speed,
        is_active=data.is_active,
        remark=data.remark,
        user=getattr(request, 'auth', None),
    )
    return _eq_out(Equipment.objects.select_related('work_center').get(id=eq.id))


@router.get('/equipment/{eq_id}', summary='设备详情')
def get_equipment(request, eq_id: str):
    eq = get_object_or_404(Equipment.objects.select_related('work_center'), id=eq_id, is_deleted=False)
    return _eq_out(eq)


@router.put('/equipment/{eq_id}', summary='更新设备')
def api_update_equipment(request, eq_id: str, data: EquipmentUpdateIn):
    eq = get_object_or_404(Equipment, id=eq_id, is_deleted=False)
    if data.name is not None:
        eq.name = data.name
    if data.work_center_id is not None:
        eq.work_center_id = data.work_center_id or None
    if data.line_name is not None:
        eq.line_name = data.line_name
    if data.rated_speed is not None:
        eq.rated_speed = data.rated_speed
    if data.is_active is not None:
        eq.is_active = data.is_active
    if data.remark is not None:
        eq.remark = data.remark
    eq.save()
    return _eq_out(Equipment.objects.select_related('work_center').get(id=eq.id))


@router.post('/equipment/{eq_id}/status', summary='切换设备状态')
def api_status(request, eq_id: str, data: StatusIn):
    eq = get_object_or_404(Equipment, id=eq_id, is_deleted=False)
    eq = update_equipment_status(eq, data.status, remark=data.remark)
    return _eq_out(Equipment.objects.select_related('work_center').get(id=eq.id))


@router.post('/equipment/{eq_id}/events', summary='登记设备事件')
def api_event(request, eq_id: str, data: EventIn):
    eq = get_object_or_404(Equipment, id=eq_id, is_deleted=False)
    evt = record_equipment_event(
        equipment=eq,
        event_type=data.event_type,
        status=data.status,
        good_qty=data.good_qty,
        scrap_qty=data.scrap_qty,
        run_minutes=data.run_minutes,
        down_minutes=data.down_minutes,
        planned_minutes=data.planned_minutes,
        event_time=data.event_time,
        source='manual',
        idempotency_key=data.idempotency_key,
        remark=data.remark,
    )
    return _evt_out(EquipmentEvent.objects.select_related('equipment').get(id=evt.id))


@router.get('/equipment/{eq_id}/oee', summary='单设备 OEE')
def api_eq_oee(request, eq_id: str, start_date: Optional[date] = None, end_date: Optional[date] = None):
    eq = get_object_or_404(Equipment, id=eq_id, is_deleted=False)
    return calc_oee(eq, start=start_date, end=end_date)


@router.get('/equipment-oee', summary='设备 OEE 一览（事件推算）')
def api_oee_list(
    request,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    work_center_id: Optional[str] = None,
):
    return list_oee(start=start_date, end=end_date, work_center_id=work_center_id)


class OeeRecordIn(Schema):
    equipment_id: str
    record_date: date
    availability: Optional[Decimal] = None
    performance: Optional[Decimal] = None
    quality: Optional[Decimal] = None
    remark: Optional[str] = None


@router.get('/oee-record', summary='设备日 OEE 列表（落库）')
def api_oee_record_list(
    request,
    equipment_id: Optional[str] = None,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
):
    return list_oee_records(
        equipment_id=equipment_id, start=start_date, end=end_date
    )


@router.post('/oee-record', summary='录入/更新设备日 OEE')
def api_oee_record_upsert(request, data: OeeRecordIn):
    rec = upsert_oee_record(
        equipment_id=data.equipment_id,
        record_date=data.record_date,
        availability=data.availability,
        performance=data.performance,
        quality=data.quality,
        remark=data.remark,
    )
    return oee_record_to_dict(rec)


@router.delete('/oee-record/{record_id}', summary='删除设备日 OEE')
def api_oee_record_delete(request, record_id: str):
    delete_oee_record(record_id)
    return {'ok': True}


@router.post('/mes/ingest', auth=None, summary='MES/IoT 产量与状态上报')
@idempotent(ttl=86400, required=True)
def api_mes_ingest(request, data: MesIngestIn):
    """
    开放上报接口：
    - Header: X-MES-Token: <MES_API_TOKEN>
    - Header: Idempotency-Key: <唯一键>（必填，也可 body.idempotency_key）
    - 错误：401 令牌无效；404 设备不存在；422 参数错误；409 处理中
    """
    token = request.headers.get('X-MES-Token') or request.headers.get('x-mes-token')
    if not verify_mes_token(token):
        raise HttpError(401, 'MES 令牌无效或未配置 MES_API_TOKEN')
    evt = mes_ingest(
        equipment_number=data.equipment_number,
        event_type=data.event_type,
        status=data.status,
        good_qty=data.good_qty,
        scrap_qty=data.scrap_qty,
        run_minutes=data.run_minutes,
        down_minutes=data.down_minutes,
        planned_minutes=data.planned_minutes,
        event_time=data.event_time,
        idempotency_key=data.idempotency_key,
        remark=data.remark,
    )
    return _evt_out(EquipmentEvent.objects.select_related('equipment').get(id=evt.id))


@router.get('/mes/docs', auth=None, summary='MES 接口说明')
def api_mes_docs(request):
    return {
        'endpoint': 'POST /api/core/mes/ingest',
        'auth': 'Header X-MES-Token',
        'idempotency': 'Header Idempotency-Key 或 body.idempotency_key（必填）',
        'error_codes': {
            '401': '令牌无效或未配置',
            '404': '设备不存在',
            '409': '幂等键处理中',
            '422': '参数校验失败',
        },
        'body_fields': [
            'equipment_number',
            'event_type(status|output|oee_sample)',
            'status',
            'good_qty',
            'scrap_qty',
            'run_minutes',
            'down_minutes',
            'planned_minutes',
            'event_time',
            'idempotency_key',
            'remark',
        ],
    }
