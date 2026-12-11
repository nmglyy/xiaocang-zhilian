# -*- coding: utf-8 -*-
"""S14：设备台账 / OEE / MES 上报"""
from __future__ import annotations

from datetime import date, datetime, time, timedelta
from decimal import Decimal
from typing import Optional

from django.conf import settings
from django.db import transaction
from django.db.models import Sum
from django.utils import timezone

from common.business_exceptions import raise_business_error
from common.error_codes import ErrorCode
from core.erp.equipment_model import Equipment, EquipmentEvent, OeeRecord
from core.erp.money_utils import to_money


def _qty(v) -> Decimal:
    return to_money(v or 0, '0.0001')


def _min(v) -> Decimal:
    return to_money(v or 0, '0.01')


def _aware(dt: datetime | None) -> datetime:
    if dt is None:
        return timezone.now()
    if timezone.is_naive(dt):
        return timezone.make_aware(dt, timezone.get_current_timezone())
    return dt


@transaction.atomic
def create_equipment(
    *,
    number: str | None = None,
    name: str,
    work_center_id: str | None = None,
    line_name: str | None = None,
    status: str = 'idle',
    rated_speed=0,
    is_active: bool = True,
    remark: str | None = None,
    user=None,
) -> Equipment:
    if status not in dict(Equipment.STATUS_CHOICES):
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '设备状态无效')
    eq = Equipment(
        number=number or Equipment.get_number(),
        name=name,
        work_center_id=work_center_id,
        line_name=line_name,
        status=status,
        rated_speed=_qty(rated_speed),
        is_active=is_active,
        remark=remark,
    )
    if user is not None:
        eq.sys_creator = user
    eq.save()
    return eq


@transaction.atomic
def update_equipment_status(equipment: Equipment, status: str, remark: str | None = None) -> Equipment:
    if status not in dict(Equipment.STATUS_CHOICES):
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '设备状态无效')
    old = equipment.status
    equipment.status = status
    equipment.save(update_fields=['status', 'sys_update_datetime'])
    EquipmentEvent.objects.create(
        equipment=equipment,
        event_type='status',
        status=status,
        event_time=timezone.now(),
        source='manual',
        remark=remark or f'{old} → {status}',
    )
    return equipment


@transaction.atomic
def record_equipment_event(
    *,
    equipment: Equipment,
    event_type: str = 'output',
    status: str | None = None,
    good_qty=0,
    scrap_qty=0,
    run_minutes=0,
    down_minutes=0,
    planned_minutes=0,
    event_time: datetime | None = None,
    source: str = 'manual',
    idempotency_key: str | None = None,
    remark: str | None = None,
) -> EquipmentEvent:
    if event_type not in dict(EquipmentEvent.EVENT_TYPE_CHOICES):
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '事件类型无效')
    if idempotency_key:
        existed = EquipmentEvent.objects.filter(idempotency_key=idempotency_key).first()
        if existed:
            return existed

    evt = EquipmentEvent(
        equipment=equipment,
        event_type=event_type,
        status=status,
        good_qty=_qty(good_qty),
        scrap_qty=_qty(scrap_qty),
        run_minutes=_min(run_minutes),
        down_minutes=_min(down_minutes),
        planned_minutes=_min(planned_minutes),
        event_time=_aware(event_time),
        source=source,
        idempotency_key=idempotency_key or None,
        remark=remark,
    )
    evt.save()
    if status and status in dict(Equipment.STATUS_CHOICES):
        equipment.status = status
        equipment.save(update_fields=['status', 'sys_update_datetime'])
    return evt


def verify_mes_token(token: str | None) -> bool:
    expected = (getattr(settings, 'MES_API_TOKEN', None) or '').strip()
    if not expected:
        # 未配置时拒绝开放上报，避免裸奔
        return False
    return bool(token) and token.strip() == expected


@transaction.atomic
def mes_ingest(
    *,
    equipment_number: str,
    event_type: str = 'output',
    status: str | None = None,
    good_qty=0,
    scrap_qty=0,
    run_minutes=0,
    down_minutes=0,
    planned_minutes=0,
    event_time: datetime | None = None,
    idempotency_key: str,
    remark: str | None = None,
) -> EquipmentEvent:
    """MES/IoT 上报入口：鉴权在 API 层；此处强制幂等键。"""
    if not idempotency_key or len(str(idempotency_key).strip()) < 8:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, 'idempotency_key 至少 8 位')
    eq = Equipment.objects.filter(number=equipment_number, is_deleted=False, is_active=True).first()
    if not eq:
        raise_business_error(ErrorCode.COMMON_NOT_FOUND, f'设备不存在或未启用: {equipment_number}', status_code=404)
    return record_equipment_event(
        equipment=eq,
        event_type=event_type,
        status=status,
        good_qty=good_qty,
        scrap_qty=scrap_qty,
        run_minutes=run_minutes,
        down_minutes=down_minutes,
        planned_minutes=planned_minutes,
        event_time=event_time,
        source='mes',
        idempotency_key=str(idempotency_key).strip(),
        remark=remark,
    )


def calc_oee(
    equipment: Equipment,
    *,
    start: date | None = None,
    end: date | None = None,
) -> dict:
    """
    OEE = 可用率 × 性能率 × 良率。
    可用率 = 运行分钟 / 计划分钟
    性能率 = 实际产出 / (运行小时 × 额定产能)
    良率   = 合格 / (合格+不良)
    缺数时对应率为 None，并写入 incomplete_reasons。
    """
    today = date.today()
    start = start or today
    end = end or today
    tz = timezone.get_current_timezone()
    start_dt = timezone.make_aware(datetime.combine(start, time.min), tz)
    end_dt = timezone.make_aware(datetime.combine(end + timedelta(days=1), time.min), tz)

    agg = EquipmentEvent.objects.filter(
        equipment=equipment,
        event_time__gte=start_dt,
        event_time__lt=end_dt,
        is_deleted=False,
    ).aggregate(
        good=Sum('good_qty'),
        scrap=Sum('scrap_qty'),
        run=Sum('run_minutes'),
        down=Sum('down_minutes'),
        planned=Sum('planned_minutes'),
    )
    good = _qty(agg['good'])
    scrap = _qty(agg['scrap'])
    run_m = _min(agg['run'])
    down_m = _min(agg['down'])
    planned_m = _min(agg['planned'])

    incomplete = []
    availability = None
    performance = None
    quality = None

    if planned_m <= 0 and run_m > 0:
        # 无计划分钟时用 运行+停机 作分母近似
        planned_m = run_m + down_m
        incomplete.append('planned_minutes_missing_used_run_plus_down')

    if planned_m > 0:
        availability = to_money(run_m / planned_m, '0.0001')
        if availability > 1:
            availability = Decimal('1')
    else:
        incomplete.append('availability_unavailable')

    rated = _qty(equipment.rated_speed)
    run_hours = run_m / Decimal('60') if run_m > 0 else Decimal('0')
    total_out = good + scrap
    if rated <= 0:
        incomplete.append('rated_speed_missing')
    elif run_hours <= 0:
        incomplete.append('run_time_missing')
    else:
        ideal = rated * run_hours
        if ideal > 0:
            performance = to_money(total_out / ideal, '0.0001')
            if performance > 1:
                performance = Decimal('1')
        else:
            incomplete.append('performance_unavailable')

    if total_out > 0:
        quality = to_money(good / total_out, '0.0001')
    else:
        incomplete.append('quality_unavailable_no_output')

    oee = None
    if availability is not None and performance is not None and quality is not None:
        oee = to_money(availability * performance * quality, '0.0001')

    return {
        'equipment_id': str(equipment.id),
        'equipment_number': equipment.number,
        'equipment_name': equipment.name,
        'work_center_id': str(equipment.work_center_id) if equipment.work_center_id else None,
        'work_center_name': equipment.work_center.name if equipment.work_center_id else None,
        'start_date': start.isoformat(),
        'end_date': end.isoformat(),
        'good_qty': good,
        'scrap_qty': scrap,
        'run_minutes': run_m,
        'down_minutes': down_m,
        'planned_minutes': planned_m,
        'rated_speed': rated,
        'availability': availability,
        'performance': performance,
        'quality': quality,
        'oee': oee,
        'incomplete': bool(incomplete),
        'incomplete_reasons': incomplete,
    }


def list_oee(
    *,
    start: date | None = None,
    end: date | None = None,
    work_center_id: str | None = None,
) -> list[dict]:
    qs = Equipment.objects.filter(is_active=True, is_deleted=False).select_related('work_center')
    if work_center_id:
        qs = qs.filter(work_center_id=work_center_id)
    return [calc_oee(eq, start=start, end=end) for eq in qs.order_by('number')]


def _norm_rate(v) -> Decimal | None:
    if v is None:
        return None
    rate = to_money(v, '0.0001')
    if rate < 0 or rate > 1:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '三率须在 0~1 之间')
    return rate


def oee_record_to_dict(rec: OeeRecord) -> dict:
    oee = rec.oee
    incomplete = rec.data_incomplete
    return {
        'id': str(rec.id),
        'equipment_id': str(rec.equipment_id),
        'equipment_number': rec.equipment.number if rec.equipment_id else None,
        'equipment_name': rec.equipment.name if rec.equipment_id else None,
        'record_date': rec.record_date.isoformat() if rec.record_date else None,
        'availability': rec.availability,
        'performance': rec.performance,
        'quality': rec.quality,
        'oee': oee,
        'incomplete': incomplete,
        'incomplete_label': '数据不足' if incomplete else None,
        'remark': rec.remark,
    }


def list_oee_records(
    *,
    equipment_id: str | None = None,
    start: date | None = None,
    end: date | None = None,
) -> list[dict]:
    qs = OeeRecord.objects.select_related('equipment').filter(is_deleted=False)
    if equipment_id:
        qs = qs.filter(equipment_id=equipment_id)
    if start:
        qs = qs.filter(record_date__gte=start)
    if end:
        qs = qs.filter(record_date__lte=end)
    return [oee_record_to_dict(r) for r in qs.order_by('-record_date', 'equipment__number')[:500]]


@transaction.atomic
def upsert_oee_record(
    *,
    equipment_id: str,
    record_date: date,
    availability=None,
    performance=None,
    quality=None,
    remark: str | None = None,
) -> OeeRecord:
    eq = Equipment.objects.filter(id=equipment_id, is_deleted=False).first()
    if not eq:
        raise_business_error(ErrorCode.COMMON_NOT_FOUND, '设备不存在', status_code=404)
    rec, _created = OeeRecord.objects.get_or_create(
        equipment_id=equipment_id,
        record_date=record_date,
        defaults={
            'availability': _norm_rate(availability),
            'performance': _norm_rate(performance),
            'quality': _norm_rate(quality),
            'remark': remark,
        },
    )
    if not _created:
        rec.availability = _norm_rate(availability)
        rec.performance = _norm_rate(performance)
        rec.quality = _norm_rate(quality)
        if remark is not None:
            rec.remark = remark
        rec.is_deleted = False
        rec.save()
    return OeeRecord.objects.select_related('equipment').get(id=rec.id)


@transaction.atomic
def delete_oee_record(record_id: str) -> None:
    rec = OeeRecord.objects.filter(id=record_id, is_deleted=False).first()
    if not rec:
        raise_business_error(ErrorCode.COMMON_NOT_FOUND, 'OEE 记录不存在', status_code=404)
    rec.is_deleted = True
    rec.save(update_fields=['is_deleted', 'sys_update_datetime'])
