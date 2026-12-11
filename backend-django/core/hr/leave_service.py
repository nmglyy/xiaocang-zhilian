# -*- coding: utf-8 -*-
"""请假 → 扣减 AttendanceDay 可报工时。"""
from __future__ import annotations

from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Optional

import requests
from django.db import transaction
from django.utils import timezone

from common.business_exceptions import raise_business_error
from common.error_codes import ErrorCode
from core.erp.money_utils import to_money
from core.hr.attendance_model import AttendanceDay
from core.hr.attendance_oa_service import _default_hours, _resolve_employee_oa_map
from core.hr.attendance_service import upsert_attendance_day
from core.hr.employee_model import Employee
from core.hr.leave_model import LeaveRecord
from core.system_config.system_config_service import SystemConfigService
from core.system_config.sync_service import OrgSyncService

MAX_DAYS = 31


def _clamp_hours(hours) -> Decimal:
    h = to_money(hours if hours is not None else 0)
    if h < 0 or h > 24:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, f'请假工时须在 0–24：{h}')
    return h


def _deduct_attendance(*, employee_id: str, leave_date: date, hours: Decimal, remark: str, operator=None):
    row = AttendanceDay.objects.filter(
        employee_id=str(employee_id), work_date=leave_date, is_deleted=False
    ).first()
    base = to_money(row.available_hours) if row else _default_hours()
    new_hours = to_money(max(Decimal('0'), base - hours))
    note = remark
    if row and row.remark:
        note = f'{row.remark}; {remark}'[:256]
    upsert_attendance_day(
        employee_id=str(employee_id),
        work_date=leave_date,
        available_hours=new_hours,
        remark=note,
        operator=operator,
    )


def _restore_attendance(*, employee_id: str, leave_date: date, hours: Decimal, operator=None):
    row = AttendanceDay.objects.filter(
        employee_id=str(employee_id), work_date=leave_date, is_deleted=False
    ).first()
    if not row:
        return
    new_hours = to_money(min(Decimal('24'), to_money(row.available_hours) + hours))
    upsert_attendance_day(
        employee_id=str(employee_id),
        work_date=leave_date,
        available_hours=new_hours,
        remark=row.remark,
        operator=operator,
    )


@transaction.atomic
def create_leave_record(
    *,
    employee_id: str,
    leave_date: date,
    hours=Decimal('8'),
    leave_type: str = 'personal',
    source: str = 'manual',
    external_id: str = '',
    remark: Optional[str] = None,
    operator=None,
    apply_deduct: bool = True,
) -> LeaveRecord:
    emp = Employee.objects.filter(id=str(employee_id), is_deleted=False).first()
    if not emp:
        raise_business_error(ErrorCode.COMMON_NOT_FOUND, '员工不存在')
    if emp.status == 'left':
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '离职员工不可登记请假')
    h = _clamp_hours(hours)
    if leave_type not in dict(LeaveRecord.TYPE_CHOICES):
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '无效请假类型')
    if source not in dict(LeaveRecord.SOURCE_CHOICES):
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '无效来源')

    ext = (external_id or '').strip()
    if ext:
        existed = LeaveRecord.objects.filter(
            source=source, external_id=ext, is_deleted=False, status='active'
        ).first()
        if existed:
            return existed

    # 同人同日手工重复：累加另开一行；OA 靠 external_id 幂等
    row = LeaveRecord(
        employee=emp,
        leave_date=leave_date,
        hours=h,
        leave_type=leave_type,
        source=source,
        external_id=ext,
        status='active',
        remark=remark,
    )
    row.sys_creator = operator
    row.save()

    if apply_deduct:
        _deduct_attendance(
            employee_id=str(emp.id),
            leave_date=leave_date,
            hours=h,
            remark=f'leave:{source}:{leave_type} {h}h',
            operator=operator,
        )
    return row


@transaction.atomic
def void_leave_record(*, leave_id: str, operator=None) -> LeaveRecord:
    row = LeaveRecord.objects.filter(id=str(leave_id), is_deleted=False).first()
    if not row:
        raise_business_error(ErrorCode.COMMON_NOT_FOUND, '请假记录不存在')
    if row.status == 'void':
        return row
    row.status = 'void'
    row.sys_modifier = operator
    row.save(update_fields=['status', 'sys_modifier', 'sys_update_datetime'])
    _restore_attendance(
        employee_id=str(row.employee_id),
        leave_date=row.leave_date,
        hours=to_money(row.hours),
        operator=operator,
    )
    return row


def _fetch_dingtalk_leaves(*, userids: list[str], date_from: date, date_to: date) -> list[dict]:
    """返回 [{userid, leave_date, hours, external_id, leave_type}]"""
    raw = SystemConfigService.get_group_raw('sync_dingtalk')
    app_key = (raw.get('app_key') or '').strip()
    app_secret = (raw.get('app_secret') or '').strip()
    if not app_key or not app_secret:
        raise_business_error(
            ErrorCode.COMMON_VALIDATION_ERROR,
            '请先配置 sync_dingtalk.app_key / app_secret',
        )
    token = OrgSyncService._dingtalk_token(app_key, app_secret)
    start_ms = int(
        datetime.combine(date_from, datetime.min.time()).timestamp() * 1000
    )
    end_ms = int(
        datetime.combine(date_to, datetime.max.time()).timestamp() * 1000
    )
    # API 单次最多 50 个 userid，且时间窗不宜过大
    results: list[dict] = []
    chunk = 50
    for i in range(0, len(userids), chunk):
        batch = userids[i : i + chunk]
        offset = 0
        while True:
            resp = requests.post(
                f'https://oapi.dingtalk.com/topapi/attendance/getleavestatus?access_token={token}',
                json={
                    'userid_list': ','.join(batch),
                    'start_time': start_ms,
                    'end_time': end_ms,
                    'offset': offset,
                    'size': 20,
                },
                timeout=30,
            )
            data = resp.json()
            if data.get('errcode') not in (0, None):
                raise_business_error(
                    ErrorCode.COMMON_VALIDATION_ERROR,
                    data.get('errmsg') or '钉钉请假查询失败',
                )
            result = data.get('result') or {}
            items = result.get('leave_status') or result.get('leave_status_list') or []
            for it in items:
                uid = str(it.get('userid') or '').strip()
                # duration_percent 单位：百分之一天；或 duration_unit
                start_ts = it.get('start_time') or it.get('start_time_stamp')
                end_ts = it.get('end_time') or it.get('end_time_stamp')
                if not uid or not start_ts:
                    continue
                try:
                    st = datetime.fromtimestamp(int(start_ts) / 1000.0, tz=timezone.utc)
                    et = (
                        datetime.fromtimestamp(int(end_ts) / 1000.0, tz=timezone.utc)
                        if end_ts
                        else st
                    )
                except (TypeError, ValueError, OSError):
                    continue
                st_local = timezone.localtime(st)
                et_local = timezone.localtime(et)
                day = st_local.date()
                # 跨天按日拆：每日默认整天工时，不足一天按间隔
                cur = day
                while cur <= et_local.date():
                    if date_from <= cur <= date_to:
                        day_start = timezone.make_aware(
                            datetime.combine(cur, datetime.min.time())
                        )
                        day_end = day_start + timedelta(days=1)
                        seg_start = max(st_local, day_start)
                        seg_end = min(et_local, day_end)
                        hours = to_money((seg_end - seg_start).total_seconds() / 3600.0)
                        if hours <= 0:
                            hours = _default_hours()
                        if hours > 24:
                            hours = Decimal('24')
                        ext_id = f"dd:{uid}:{cur.isoformat()}:{it.get('start_time')}"
                        results.append(
                            {
                                'userid': uid,
                                'leave_date': cur,
                                'hours': hours,
                                'external_id': ext_id[:128],
                                'leave_type': 'other',
                            }
                        )
                    cur = cur + timedelta(days=1)
            has_more = bool(result.get('has_more'))
            if not has_more:
                break
            offset += 20
    return results


def _fetch_wecom_leaves(*, userids: list[str], date_from: date, date_to: date) -> list[dict]:
    """
    企微薄做：用打卡日报异常/请假字段（getcheckin_daydata）。
    无请假明细时返回空列表；测试可 mock。
    """
    raw = SystemConfigService.get_group_raw('sync_wecom')
    corp_id = (raw.get('corp_id') or '').strip()
    secret = (raw.get('checkin_secret') or raw.get('corp_secret') or '').strip()
    if not corp_id or not secret:
        raise_business_error(
            ErrorCode.COMMON_VALIDATION_ERROR,
            '请先配置 sync_wecom.corp_id 与 corp_secret（或 checkin_secret）',
        )
    token = OrgSyncService._wecom_token(corp_id, secret)
    results: list[dict] = []
    # 企微接口按日拉取
    cur = date_from
    while cur <= date_to:
        start_ts = int(datetime.combine(cur, datetime.min.time()).timestamp())
        end_ts = int(datetime.combine(cur, datetime.max.time()).timestamp())
        for i in range(0, len(userids), 100):
            batch = userids[i : i + 100]
            resp = requests.post(
                f'https://qyapi.weixin.qq.com/cgi-bin/checkin/getcheckin_daydata?access_token={token}',
                json={
                    'starttime': start_ts,
                    'endtime': end_ts,
                    'useridlist': batch,
                },
                timeout=30,
            )
            data = resp.json()
            if data.get('errcode') not in (0, None):
                # 无权限时给出明确提示
                raise_business_error(
                    ErrorCode.COMMON_VALIDATION_ERROR,
                    data.get('errmsg') or '企微请假/打卡日报查询失败',
                )
            for it in data.get('datas') or data.get('checkindata') or []:
                base = it.get('base_info') or it
                uid = str(base.get('acctid') or base.get('userid') or '').strip()
                if not uid:
                    continue
                # summary_info.except_days / sp_items 等
                summary = it.get('summary_info') or {}
                except_days = to_money(summary.get('except_days') or 0)
                # sp_items: 假勤申请
                sp_items = it.get('sp_items') or it.get('holiday_infos') or []
                if sp_items:
                    for sp in sp_items:
                        # duration 秒或天
                        dur = sp.get('duration') or sp.get('time') or 0
                        try:
                            dur_f = float(dur)
                        except (TypeError, ValueError):
                            dur_f = 0
                        if dur_f > 24:  # 秒
                            hours = to_money(dur_f / 3600.0)
                        elif dur_f > 0:
                            hours = to_money(dur_f * float(_default_hours()))
                        else:
                            hours = _default_hours()
                        if hours > 24:
                            hours = Decimal('24')
                        if hours <= 0:
                            continue
                        ext_id = f"ww:{uid}:{cur.isoformat()}:{sp.get('type') or sp.get('name') or 'leave'}"
                        results.append(
                            {
                                'userid': uid,
                                'leave_date': cur,
                                'hours': hours,
                                'external_id': ext_id[:128],
                                'leave_type': 'other',
                            }
                        )
                elif except_days > 0:
                    hours = to_money(min(Decimal('24'), except_days * _default_hours()))
                    ext_id = f"ww:{uid}:{cur.isoformat()}:except"
                    results.append(
                        {
                            'userid': uid,
                            'leave_date': cur,
                            'hours': hours,
                            'external_id': ext_id[:128],
                            'leave_type': 'other',
                        }
                    )
        cur = cur + timedelta(days=1)
    return results


@transaction.atomic
def sync_leave_from_oa(
    *,
    provider: str,
    date_from: date,
    date_to: date,
    operator=None,
) -> dict:
    provider = (provider or '').strip().lower()
    if provider not in ('wecom', 'dingtalk'):
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, 'provider 仅支持 wecom / dingtalk')
    if date_to < date_from:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '结束日期不能早于开始日期')
    if (date_to - date_from).days + 1 > MAX_DAYS:
        raise_business_error(
            ErrorCode.COMMON_VALIDATION_ERROR,
            f'单次同步最多 {MAX_DAYS} 天',
        )

    oa_map = _resolve_employee_oa_map(provider)
    if not oa_map:
        raise_business_error(
            ErrorCode.COMMON_VALIDATION_ERROR,
            '没有可匹配的员工：请先绑定企微/钉钉账号或保证手机号一致',
        )
    userids = list(oa_map.keys())
    if provider == 'wecom':
        raw_items = _fetch_wecom_leaves(userids=userids, date_from=date_from, date_to=date_to)
    else:
        raw_items = _fetch_dingtalk_leaves(userids=userids, date_from=date_from, date_to=date_to)

    created = 0
    skipped = 0
    unmatched = 0
    for it in raw_items:
        emp = oa_map.get(it['userid'])
        if not emp:
            unmatched += 1
            continue
        ext = (it.get('external_id') or '').strip()
        if ext and LeaveRecord.objects.filter(
            source=provider, external_id=ext, is_deleted=False, status='active'
        ).exists():
            skipped += 1
            continue
        create_leave_record(
            employee_id=str(emp.id),
            leave_date=it['leave_date'],
            hours=it['hours'],
            leave_type=it.get('leave_type') or 'other',
            source=provider,
            external_id=ext,
            remark=f'oa:{provider}',
            operator=operator,
            apply_deduct=True,
        )
        created += 1

    return {
        'provider': provider,
        'date_from': date_from.isoformat(),
        'date_to': date_to.isoformat(),
        'fetched': len(raw_items),
        'created': created,
        'skipped': skipped,
        'unmatched': unmatched,
    }
