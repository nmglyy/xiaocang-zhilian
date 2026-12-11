# -*- coding: utf-8 -*-
"""出勤可报工时：报工校验 + 登记与 Excel 汇总导入（硬件中立）。"""
from __future__ import annotations

import io
from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from django.db import transaction
from django.db.models import Sum
from openpyxl import Workbook, load_workbook

from common.business_exceptions import raise_business_error
from common.error_codes import ErrorCode
from core.erp.money_utils import to_money
from core.erp.project_model import ProjectTimesheet
from core.hr.attendance_model import AttendanceDay
from core.hr.employee_model import Employee
from core.system_config.system_config_service import SystemConfigService

HR_CONFIG_GROUP = 'hr'
# none | warn | block
DEFAULT_ATTENDANCE_MODE = 'warn'

ATTENDANCE_HEADERS = ['工号', '日期', '可报工时', '备注']


def attendance_check_mode() -> str:
    raw = (
        SystemConfigService.get_value(
            HR_CONFIG_GROUP, 'timesheet_attendance_mode', DEFAULT_ATTENDANCE_MODE
        )
        or DEFAULT_ATTENDANCE_MODE
    ).strip().lower()
    if raw in {'1', 'true', 'yes', 'on', 'block', 'hard', 'rigid'}:
        return 'block'
    if raw in {'0', 'false', 'no', 'off', 'none'}:
        return 'none'
    return 'warn'


def available_hours_on(*, employee_id: str, work_date: date) -> Optional[Decimal]:
    row = AttendanceDay.objects.filter(
        employee_id=str(employee_id),
        work_date=work_date,
        is_deleted=False,
    ).first()
    if not row:
        return None
    return to_money(row.available_hours or 0)


def used_timesheet_hours(
    *,
    employee_id: str,
    work_date: date,
    exclude_timesheet_id: Optional[str] = None,
) -> Decimal:
    qs = ProjectTimesheet.objects.filter(
        employee_id=str(employee_id),
        work_date=work_date,
        is_deleted=False,
    )
    if exclude_timesheet_id:
        qs = qs.exclude(id=exclude_timesheet_id)
    return to_money(qs.aggregate(s=Sum('hours'))['s'] or 0)


def check_timesheet_against_attendance(
    *,
    employee_id: Optional[str],
    work_date: date,
    hours,
    exclude_timesheet_id: Optional[str] = None,
    mode: Optional[str] = None,
) -> Optional[str]:
    """
    若存在出勤日记录，则校验累计报工时不超过可报工时。
    返回警告文案；block 模式直接抛业务异常。无出勤记录则不拦。
    """
    if not employee_id:
        return None
    mode = (mode or attendance_check_mode()).lower()
    if mode == 'none':
        return None
    available = available_hours_on(employee_id=str(employee_id), work_date=work_date)
    if available is None:
        return None
    used = used_timesheet_hours(
        employee_id=str(employee_id),
        work_date=work_date,
        exclude_timesheet_id=exclude_timesheet_id,
    )
    total = to_money(used + to_money(hours or 0))
    if total <= available + Decimal('0.001'):
        return None
    msg = f'报工工时 {total} 超过当日可报工时 {available}（已报 {used}）'
    if mode == 'block':
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, msg)
    return msg


def _parse_date(value) -> date:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    text = str(value).strip()
    for fmt in ('%Y-%m-%d', '%Y/%m/%d', '%Y.%m.%d', '%Y%m%d'):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, f'无效日期: {value}')


def upsert_attendance_day(
    *,
    employee_id: Optional[str] = None,
    employee_code: Optional[str] = None,
    work_date,
    available_hours=Decimal('8'),
    remark: Optional[str] = None,
    operator=None,
) -> AttendanceDay:
    emp = None
    if employee_id:
        emp = Employee.objects.filter(id=str(employee_id), is_deleted=False).first()
    elif employee_code:
        code = str(employee_code).strip()
        emp = Employee.objects.filter(code=code, is_deleted=False).first()
    if not emp:
        raise_business_error(
            ErrorCode.COMMON_NOT_FOUND,
            f'员工不存在: {employee_id or employee_code}',
        )
    wd = work_date if isinstance(work_date, date) else _parse_date(work_date)
    hours = to_money(available_hours if available_hours is not None else 8)
    if hours < 0 or hours > 24:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, f'可报工时须在 0–24：{hours}')

    row = AttendanceDay.objects.filter(
        employee_id=emp.id, work_date=wd, is_deleted=False
    ).first()
    if row:
        row.available_hours = hours
        row.remark = remark
        if operator is not None:
            row.sys_modifier = operator
        row.save()
    else:
        row = AttendanceDay(
            employee=emp,
            work_date=wd,
            available_hours=hours,
            remark=remark,
        )
        if operator is not None:
            row.sys_creator = operator
        row.save()
    return row


def build_attendance_template() -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = '出勤汇总'
    ws.append(ATTENDANCE_HEADERS)
    ws.append(['E001', '2026-11-01', 8, '示例行可删'])
    ws.append(['E001', '2026-11-02', 7.5, ''])
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _read_attendance_rows(file_bytes: bytes) -> list[dict]:
    wb = load_workbook(filename=io.BytesIO(file_bytes), data_only=True)
    ws = wb.active
    rows = list(ws.iter_rows(values_only=True))
    if not rows:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, 'Excel 为空')
    headers = [str(c).strip() if c is not None else '' for c in rows[0]]
    for h in ATTENDANCE_HEADERS[:3]:  # 备注可选
        if h not in headers:
            raise_business_error(
                ErrorCode.COMMON_VALIDATION_ERROR,
                f'缺少列「{h}」，请先下载模板',
                data={'expected': ATTENDANCE_HEADERS, 'actual': headers},
            )
    col_index = {h: headers.index(h) for h in ATTENDANCE_HEADERS if h in headers}
    result = []
    for row in rows[1:]:
        if not row or all(c is None or str(c).strip() == '' for c in row):
            continue
        item = {}
        for h, idx in col_index.items():
            item[h] = row[idx] if idx < len(row) else None
        result.append(item)
    return result


@transaction.atomic
def import_attendance_excel(file_bytes: bytes, *, operator=None) -> dict:
    """导入出勤汇总。成功行覆盖同日记录；失败行收集到 errors。"""
    sheet_rows = _read_attendance_rows(file_bytes)
    if not sheet_rows:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '无有效数据行')

    created = 0
    updated = 0
    errors: list[dict] = []
    for i, raw in enumerate(sheet_rows, start=2):
        code = raw.get('工号')
        if code is None or str(code).strip() == '':
            errors.append({'row': i, 'error': '工号为空'})
            continue
        try:
            wd = _parse_date(raw.get('日期'))
            hours_raw = raw.get('可报工时')
            hours = to_money(8 if hours_raw is None or str(hours_raw).strip() == '' else hours_raw)
            remark_val = raw.get('备注')
            remark = None if remark_val is None else str(remark_val).strip() or None
            existed = AttendanceDay.objects.filter(
                employee__code=str(code).strip(),
                employee__is_deleted=False,
                work_date=wd,
                is_deleted=False,
            ).exists()
            upsert_attendance_day(
                employee_code=str(code).strip(),
                work_date=wd,
                available_hours=hours,
                remark=remark,
                operator=operator,
            )
            if existed:
                updated += 1
            else:
                created += 1
        except Exception as e:
            from common.business_exceptions import BusinessException

            msg = e.message if isinstance(e, BusinessException) else str(e)
            errors.append({'row': i, 'error': msg, 'code': str(code)})

    return {
        'total': len(sheet_rows),
        'created': created,
        'updated': updated,
        'failed': len(errors),
        'errors': errors[:50],
    }
