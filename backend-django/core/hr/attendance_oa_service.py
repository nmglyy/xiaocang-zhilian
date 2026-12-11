# -*- coding: utf-8 -*-
"""
企微 / 钉钉打卡 → AttendanceDay（H4-03 薄做）。

绑定口径：
- 企微：Employee.user.wecom_userid，或同手机号 User.wecom_userid
- 钉钉：Employee.user.dingtalk_unionid（组织同步写入的 unionid/userid）

工时口径（薄）：
- ≥2 次打卡：首末间隔小时（0–24）
- 仅 1 次：用默认可报工时（配置 hr.oa_attendance_default_hours，默认 8）
- 无打卡：跳过（不抹已有出勤，除非 overwrite 且显式扩展；本版不写零）
"""
from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, timedelta, timezone as dt_timezone
from decimal import Decimal
from typing import Optional

import requests
from django.db import transaction
from django.utils import timezone

from common.business_exceptions import raise_business_error
from common.error_codes import ErrorCode
from core.erp.money_utils import to_money
from core.hr.attendance_service import upsert_attendance_day
from core.hr.employee_model import Employee
from core.system_config.system_config_service import SystemConfigService
from core.system_config.sync_service import OrgSyncService
from core.user.user_model import User

HR_CONFIG_GROUP = 'hr'
DEFAULT_HOURS = Decimal('8')
MAX_DAYS = 31


def _default_hours() -> Decimal:
    raw = SystemConfigService.get_value(HR_CONFIG_GROUP, 'oa_attendance_default_hours', '8')
    try:
        h = to_money(raw or 8)
    except Exception:
        h = DEFAULT_HOURS
    if h <= 0 or h > 24:
        return DEFAULT_HOURS
    return h


def _resolve_employee_oa_map(provider: str) -> dict[str, Employee]:
    """external_userid -> Employee（在职/试用优先绑定账号）。"""
    emps = list(
        Employee.objects.filter(is_deleted=False, status__in=('active', 'probation'))
        .select_related('user')
    )
    result: dict[str, Employee] = {}

    if provider == 'wecom':
        for emp in emps:
            uid = ''
            if emp.user_id and emp.user:
                uid = (emp.user.wecom_userid or '').strip()
            if uid:
                result.setdefault(uid, emp)
        # 手机号回退
        mobiles = { (e.mobile or '').strip() for e in emps if (e.mobile or '').strip() }
        if mobiles:
            users = User.objects.filter(
                is_deleted=False, mobile__in=list(mobiles)
            ).exclude(wecom_userid__isnull=True).exclude(wecom_userid='')
            mobile_to_emp = {
                (e.mobile or '').strip(): e for e in emps if (e.mobile or '').strip()
            }
            for u in users:
                emp = mobile_to_emp.get((u.mobile or '').strip())
                uid = (u.wecom_userid or '').strip()
                if emp and uid:
                    result.setdefault(uid, emp)
    elif provider == 'dingtalk':
        for emp in emps:
            uid = ''
            if emp.user_id and emp.user:
                uid = (emp.user.dingtalk_unionid or '').strip()
            if uid:
                result.setdefault(uid, emp)
        mobiles = { (e.mobile or '').strip() for e in emps if (e.mobile or '').strip() }
        if mobiles:
            users = User.objects.filter(
                is_deleted=False, mobile__in=list(mobiles)
            ).exclude(dingtalk_unionid__isnull=True).exclude(dingtalk_unionid='')
            mobile_to_emp = {
                (e.mobile or '').strip(): e for e in emps if (e.mobile or '').strip()
            }
            for u in users:
                emp = mobile_to_emp.get((u.mobile or '').strip())
                uid = (u.dingtalk_unionid or '').strip()
                if emp and uid:
                    result.setdefault(uid, emp)
    else:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, f'不支持的提供方: {provider}')
    return result


def _hours_from_punches(timestamps: list[datetime], default_hours: Decimal) -> Decimal:
    if not timestamps:
        return Decimal('0')
    stamps = sorted(timestamps)
    if len(stamps) == 1:
        return default_hours
    delta = (stamps[-1] - stamps[0]).total_seconds() / 3600.0
    hours = to_money(delta)
    if hours < 0:
        hours = Decimal('0')
    if hours > 24:
        hours = Decimal('24')
    # 间隔过短（误打）仍给默认半天以上体验：<0.5h 用默认
    if hours < Decimal('0.5'):
        return default_hours
    return hours


def _fetch_wecom_checkins(
    *,
    userids: list[str],
    date_from: date,
    date_to: date,
) -> list[dict]:
    raw = SystemConfigService.get_group_raw('sync_wecom')
    corp_id = (raw.get('corp_id') or '').strip()
    # 打卡应用 secret 优先；否则复用通讯录 secret（需具备打卡权限）
    secret = (raw.get('checkin_secret') or raw.get('corp_secret') or '').strip()
    if not corp_id or not secret:
        raise_business_error(
            ErrorCode.COMMON_VALIDATION_ERROR,
            '请先配置 sync_wecom.corp_id 与 corp_secret（或 checkin_secret）',
        )
    token = OrgSyncService._wecom_token(corp_id, secret)
    tz = timezone.get_current_timezone()
    start_dt = timezone.make_aware(datetime.combine(date_from, datetime.min.time()), tz)
    end_dt = timezone.make_aware(datetime.combine(date_to, datetime.max.time()), tz)
    start = int(start_dt.timestamp())
    end = int(end_dt.timestamp())

    records: list[dict] = []
    # 企微限制：useridlist ≤100，时间跨度 ≤30 天
    for i in range(0, len(userids), 100):
        chunk = userids[i : i + 100]
        resp = requests.post(
            'https://qyapi.weixin.qq.com/cgi-bin/checkin/getcheckindata',
            params={'access_token': token},
            json={
                'opencheckindatatype': 3,
                'starttime': start,
                'endtime': end,
                'useridlist': chunk,
            },
            timeout=30,
        )
        data = resp.json()
        if data.get('errcode') not in (0, None):
            raise_business_error(
                ErrorCode.COMMON_VALIDATION_ERROR,
                f"企微打卡拉取失败: {data.get('errmsg') or data}",
            )
        records.extend(data.get('checkindata') or [])
    return records


def _fetch_dingtalk_checkins(
    *,
    userids: list[str],
    date_from: date,
    date_to: date,
) -> list[dict]:
    raw = SystemConfigService.get_group_raw('sync_dingtalk')
    app_key = (raw.get('app_key') or '').strip()
    app_secret = (raw.get('app_secret') or '').strip()
    if not app_key or not app_secret:
        raise_business_error(
            ErrorCode.COMMON_VALIDATION_ERROR,
            '请先配置 sync_dingtalk.app_key / app_secret',
        )
    token = OrgSyncService._dingtalk_token(app_key, app_secret)
    # 钉钉 listRecord 跨度建议 ≤7 天，这里按 7 天切片
    records: list[dict] = []
    cursor = date_from
    while cursor <= date_to:
        slice_end = min(cursor + timedelta(days=6), date_to)
        from_str = f'{cursor.isoformat()} 00:00:00'
        to_str = f'{slice_end.isoformat()} 23:59:59'
        for i in range(0, len(userids), 50):
            chunk = userids[i : i + 50]
            resp = requests.post(
                'https://oapi.dingtalk.com/attendance/listRecord',
                params={'access_token': token},
                json={
                    'userIds': chunk,
                    'checkDateFrom': from_str,
                    'checkDateTo': to_str,
                },
                timeout=30,
            )
            data = resp.json()
            if data.get('errcode') not in (0, None):
                raise_business_error(
                    ErrorCode.COMMON_VALIDATION_ERROR,
                    f"钉钉打卡拉取失败: {data.get('errmsg') or data}",
                )
            records.extend(data.get('recordresult') or [])
        cursor = slice_end + timedelta(days=1)
    return records


def _group_wecom(records: list[dict]) -> dict[tuple[str, date], list[datetime]]:
    grouped: dict[tuple[str, date], list[datetime]] = defaultdict(list)
    for row in records:
        uid = (row.get('userid') or '').strip()
        ts = row.get('checkin_time')
        if not uid or ts is None:
            continue
        try:
            dt = datetime.fromtimestamp(int(ts), tz=dt_timezone.utc)
        except (TypeError, ValueError, OSError):
            continue
        local = timezone.localtime(dt) if timezone.is_aware(dt) else dt
        grouped[(uid, local.date())].append(local)
    return grouped


def _group_dingtalk(records: list[dict]) -> dict[tuple[str, date], list[datetime]]:
    grouped: dict[tuple[str, date], list[datetime]] = defaultdict(list)
    for row in records:
        uid = (row.get('userId') or row.get('userid') or '').strip()
        ts = row.get('userCheckTime') or row.get('checkTime') or row.get('baseCheckTime')
        if not uid or ts is None:
            continue
        try:
            # ms or seconds
            val = int(ts)
            if val > 10_000_000_000:
                val = val / 1000.0
            dt = datetime.fromtimestamp(val, tz=dt_timezone.utc)
        except (TypeError, ValueError, OSError):
            continue
        local = timezone.localtime(dt) if timezone.is_aware(dt) else dt
        grouped[(uid, local.date())].append(local)
    return grouped


@transaction.atomic
def sync_attendance_from_oa(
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
            '没有可匹配的员工：请先绑定员工账号的企微/钉钉 ID，或保证手机号一致',
        )

    userids = list(oa_map.keys())
    default_h = _default_hours()

    if provider == 'wecom':
        raw_records = _fetch_wecom_checkins(userids=userids, date_from=date_from, date_to=date_to)
        grouped = _group_wecom(raw_records)
        remark_prefix = 'oa:wecom'
    else:
        raw_records = _fetch_dingtalk_checkins(userids=userids, date_from=date_from, date_to=date_to)
        grouped = _group_dingtalk(raw_records)
        remark_prefix = 'oa:dingtalk'

    created = 0
    updated = 0
    skipped = 0
    unmatched = 0

    for (uid, work_date), punches in grouped.items():
        emp = oa_map.get(uid)
        if not emp:
            unmatched += 1
            continue
        if work_date < date_from or work_date > date_to:
            continue
        hours = _hours_from_punches(punches, default_h)
        if hours <= 0:
            skipped += 1
            continue
        from core.hr.attendance_model import AttendanceDay

        existed = AttendanceDay.objects.filter(
            employee_id=emp.id, work_date=work_date, is_deleted=False
        ).exists()
        upsert_attendance_day(
            employee_id=str(emp.id),
            work_date=work_date,
            available_hours=hours,
            remark=f'{remark_prefix} punches={len(punches)}',
            operator=operator,
        )
        if existed:
            updated += 1
        else:
            created += 1

    return {
        'provider': provider,
        'date_from': date_from.isoformat(),
        'date_to': date_to.isoformat(),
        'bound_users': len(oa_map),
        'raw_records': len(raw_records),
        'created': created,
        'updated': updated,
        'skipped': skipped,
        'unmatched': unmatched,
        'default_hours': str(default_h),
    }
