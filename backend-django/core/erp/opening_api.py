# -*- coding: utf-8 -*-
"""
期初建账 API：模板下载、Excel 导入、锁定
"""
from ninja import Router, Schema, File
from ninja.files import UploadedFile
from django.http import HttpResponse

from common.business_exceptions import BusinessException, raise_business_error
from common.error_codes import ErrorCode
from common.fu_schema import response_success
from core.erp import opening_service as svc

router = Router()


class OpeningLockSchema(Schema):
    scope: str  # inventory | partner | account | all
    locked: bool = True
    remark: str | None = None


class OpeningStatusItem(Schema):
    scope: str
    scope_display: str
    is_locked: bool
    locked_at: str | None = None
    locked_by: str | None = None
    remark: str | None = None


@router.get('/erp/opening/status', summary='获取期初锁定状态')
def opening_status(request):
    rows = svc.get_opening_status()
    for row in rows:
        if row.get('locked_at'):
            row['locked_at'] = row['locked_at'].isoformat()
    return rows


@router.post('/erp/opening/lock', summary='锁定/解锁期初')
def opening_lock(request, data: OpeningLockSchema):
    username = getattr(request.auth, 'username', '') or ''
    remark = data.remark or ''
    if data.scope == 'all':
        locks = svc.set_opening_lock_all(data.locked, username=username, remark=remark)
        return response_success(
            '期初已全部锁定' if data.locked else '期初已全部解锁',
            data=[{'scope': x.scope, 'is_locked': x.is_locked} for x in locks],
        )
    lock = svc.set_opening_lock(data.scope, data.locked, username=username, remark=remark)
    return response_success(
        f'{lock.get_scope_display()}已{"锁定" if data.locked else "解锁"}',
        data={'scope': lock.scope, 'is_locked': lock.is_locked},
    )


@router.get('/erp/opening/template/{kind}', summary='下载期初导入模板')
def download_opening_template(request, kind: str):
    if kind not in ('inventory', 'partner', 'account'):
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '模板类型须为 inventory/partner/account')
    content = svc.build_template_workbook(kind)
    resp = HttpResponse(
        content,
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    )
    ascii_names = {
        'inventory': 'opening_inventory_template.xlsx',
        'partner': 'opening_partner_template.xlsx',
        'account': 'opening_account_template.xlsx',
    }
    resp['Content-Disposition'] = f'attachment; filename="{ascii_names[kind]}"'
    return resp


def _import_result_or_raise(result: dict, label: str):
    if result['error_count'] and not result['success_count']:
        raise_business_error(
            ErrorCode.COMMON_VALIDATION_ERROR,
            f'{label}失败，共 {result["error_count"]} 行错误',
            data=result,
        )
    return response_success(
        f'{label}完成：成功 {result["success_count"]}，失败 {result["error_count"]}',
        data=result,
    )


@router.post('/erp/opening/import/inventory', summary='导入库存期初')
def import_opening_inventory(request, file: UploadedFile = File(...)):
    try:
        result = svc.import_inventory_opening(file.read())
    except BusinessException:
        raise
    except Exception as e:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, f'导入失败: {e}')
    return _import_result_or_raise(result, '库存期初导入')


@router.post('/erp/opening/import/partner', summary='导入往来期初')
def import_opening_partner(request, file: UploadedFile = File(...)):
    try:
        result = svc.import_partner_opening(file.read())
    except BusinessException:
        raise
    except Exception as e:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, f'导入失败: {e}')
    return _import_result_or_raise(result, '往来期初导入')


@router.post('/erp/opening/import/account', summary='导入账户期初')
def import_opening_account(request, file: UploadedFile = File(...)):
    try:
        result = svc.import_account_opening(file.read())
    except BusinessException:
        raise
    except Exception as e:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, f'导入失败: {e}')
    return _import_result_or_raise(result, '账户期初导入')
