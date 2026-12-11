# -*- coding: utf-8 -*-
from datetime import date
from decimal import Decimal
from typing import List, Optional

from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from ninja import File, Router, Schema
from ninja.files import UploadedFile
from ninja.pagination import paginate

from common.business_exceptions import BusinessException, raise_business_error
from common.error_codes import ErrorCode
from common.fu_pagination import MyPagination
from common.fu_schema import response_success
from core.hr.attendance_model import AttendanceDay
from core.hr.attendance_oa_service import sync_attendance_from_oa
from core.hr.attendance_service import (
    build_attendance_template,
    import_attendance_excel,
    upsert_attendance_day,
)

router = Router()


class AttendanceIn(Schema):
    employee_id: str
    work_date: date
    available_hours: Decimal = Decimal('8')
    remark: Optional[str] = None


class AttendanceOut(Schema):
    id: str
    employee_id: str
    employee_code: Optional[str] = None
    employee_name: Optional[str] = None
    work_date: date
    available_hours: Decimal
    remark: Optional[str] = None


class AttendanceBatchIn(Schema):
    rows: List[AttendanceIn]


def _out(row: AttendanceDay) -> dict:
    emp = row.employee
    return {
        'id': str(row.id),
        'employee_id': str(row.employee_id),
        'employee_code': getattr(emp, 'code', None),
        'employee_name': getattr(emp, 'name', None),
        'work_date': row.work_date,
        'available_hours': row.available_hours,
        'remark': row.remark,
    }


@router.get('/hr/attendance-days', response=List[AttendanceOut], summary='出勤日列表')
@paginate(MyPagination)
def list_attendance(
    request,
    employee_id: Optional[str] = None,
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
):
    qs = AttendanceDay.objects.filter(is_deleted=False).select_related('employee')
    if employee_id:
        qs = qs.filter(employee_id=employee_id)
    if date_from:
        qs = qs.filter(work_date__gte=date_from)
    if date_to:
        qs = qs.filter(work_date__lte=date_to)
    return [_out(x) for x in qs]


@router.post('/hr/attendance-days', response=AttendanceOut, summary='登记/覆盖出勤日')
def upsert_attendance(request, data: AttendanceIn):
    row = upsert_attendance_day(
        employee_id=data.employee_id,
        work_date=data.work_date,
        available_hours=data.available_hours,
        remark=data.remark,
        operator=request.auth,
    )
    row = AttendanceDay.objects.select_related('employee').get(id=row.id)
    return _out(row)


@router.post('/hr/attendance-days/batch', summary='批量导入出勤日(JSON)')
def batch_attendance(request, data: AttendanceBatchIn):
    count = 0
    for item in data.rows:
        upsert_attendance_day(
            employee_id=item.employee_id,
            work_date=item.work_date,
            available_hours=item.available_hours,
            remark=item.remark,
            operator=request.auth,
        )
        count += 1
    return response_success(f'已保存 {count} 条')


@router.get('/hr/attendance-days/import-template', summary='下载出勤汇总导入模板')
def download_attendance_template(request):
    content = build_attendance_template()
    resp = HttpResponse(
        content,
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    )
    resp['Content-Disposition'] = 'attachment; filename="hr_attendance_template.xlsx"'
    return resp


@router.post('/hr/attendance-days/import', summary='Excel 导入出勤汇总')
def import_attendance(request, file: UploadedFile = File(...)):
    try:
        result = import_attendance_excel(file.read(), operator=request.auth)
    except BusinessException:
        raise
    except Exception as e:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, f'导入失败: {e}')
    if result['failed'] and result['created'] == 0 and result['updated'] == 0:
        raise_business_error(
            ErrorCode.COMMON_VALIDATION_ERROR,
            f"导入全部失败（{result['failed']} 行）",
            data=result,
        )
    return result


class AttendanceOaSyncIn(Schema):
    provider: str  # wecom | dingtalk
    date_from: date
    date_to: date


@router.post('/hr/attendance-days/sync-oa', summary='从企微/钉钉同步打卡为可报工时')
def sync_attendance_oa(request, data: AttendanceOaSyncIn):
    try:
        result = sync_attendance_from_oa(
            provider=data.provider,
            date_from=data.date_from,
            date_to=data.date_to,
            operator=request.auth,
        )
    except BusinessException:
        raise
    except Exception as e:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, f'同步失败: {e}')
    return result


@router.delete('/hr/attendance-days/{row_id}', summary='删除出勤日')
def delete_attendance(request, row_id: str):
    row = get_object_or_404(AttendanceDay, id=row_id, is_deleted=False)
    row.is_deleted = True
    row.sys_modifier = request.auth
    row.save(update_fields=['is_deleted', 'sys_modifier', 'sys_update_datetime'])
    return response_success()
